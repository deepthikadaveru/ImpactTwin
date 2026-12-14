"""Compare archive scanning, DuckDB indexing, and deduplicated Parquet reconstruction."""
import argparse
from ctypes import POINTER, Structure, byref, c_size_t, c_ulong, c_void_p, sizeof
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter

from impacttwin.services.dataset_catalog import (
    CACHE_LIMIT, canonical_sha, configuration_metrics, configuration_parts, demonstration_rows, reconstruct,
    scenario_id,
)
from impacttwin.services.gnnet_examples import load_configuration, source_root


def peak_bytes():
    if os.name != "nt":
        from resource import RUSAGE_SELF, getrusage
        import sys
        return getrusage(RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)

    from ctypes import windll

    class Memory(Structure):
        _fields_ = [("cb", c_ulong), ("faults", c_ulong)] + [
            (field, c_size_t) for field in ("peak", "working", "peak_paged", "paged",
                                          "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")
        ]

    memory = Memory()
    memory.cb = sizeof(memory)
    current = windll.kernel32.GetCurrentProcess
    current.restype = c_void_p
    memory_info = windll.psapi.GetProcessMemoryInfo
    memory_info.argtypes = (c_void_p, POINTER(Memory), c_ulong)
    if not memory_info(current(), byref(memory), sizeof(memory)):
        raise OSError("Could not measure process working set.")
    return memory.peak


def documents(root):
    for key, _, members, rows in demonstration_rows(root):
        for row in rows:
            yield load_configuration(root, key, row, members=members)


def distribution(seconds):
    ordered = sorted(seconds)
    return {"n": len(ordered), "median_ms": round(median(ordered) * 1e3, 3),
            "p95_ms": round(ordered[(95 * len(ordered) + 99) // 100 - 1] * 1e3, 3)}


def dump(data):
    return json.dumps(data, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def build(connection, mode, output, root):
    connection.execute("""CREATE TABLE catalog (id VARCHAR PRIMARY KEY, archive VARCHAR, row_index INTEGER,
        scenario VARCHAR, nodes INTEGER, intensity DOUBLE, max_load DOUBLE, max_hops INTEGER,
        topology VARCHAR, routing VARCHAR)""")
    if mode == "parquet":
        connection.execute("CREATE TEMP TABLE topologies (id VARCHAR PRIMARY KEY, nodes VARCHAR, links VARCHAR)")
        connection.execute("CREATE TEMP TABLE routings (id VARCHAR PRIMARY KEY, routes VARCHAR)")
        connection.execute("CREATE TEMP TABLE configurations (id VARCHAR PRIMARY KEY, capacities VARCHAR, "
                           "provenance VARCHAR, flows VARCHAR)")
    for document in documents(root):
        parts = configuration_parts(document)
        metrics = configuration_metrics(document)
        provenance = document.provenance
        connection.execute("INSERT INTO catalog VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
            parts["id"], provenance.archive, provenance.row, provenance.scenario, metrics["node_count"],
            metrics["intensity"], metrics["max_load"], metrics["max_hops"], parts["topology_id"], parts["routing_id"],
        ])
        if mode == "parquet":
            connection.execute("INSERT INTO topologies VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                               [parts["topology_id"], dump(parts["nodes"]), dump(parts["links"])])
            connection.execute("INSERT INTO routings VALUES (?, ?) ON CONFLICT DO NOTHING",
                               [parts["routing_id"], dump(parts["routes"])])
            connection.execute("INSERT INTO configurations VALUES (?, ?, ?, ?)",
                               [parts["id"], dump(parts["capacities"]), dump(parts["provenance"]), dump(parts["flows"])])
    connection.execute("CREATE INDEX node_load ON catalog (nodes, max_load)")
    if mode == "parquet":
        for table in ("topologies", "routings", "configurations"):
            path = str(output / f"{table}.parquet")
            connection.execute(f"COPY {table} TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [path])
    connection.execute("CHECKPOINT")


def run(mode, output, root, repeats):
    output.mkdir()
    started = perf_counter()
    connection = None
    if mode != "archive":
        import duckdb
        connection = duckdb.connect(str(output / "metadata.duckdb"),
                                    config={"memory_limit": "256MB", "threads": 1})
        build(connection, mode, output, root)
    ingest_seconds = perf_counter() - started if connection is not None else 0.0

    def search(nodes, load):
        if connection is None:
            return sorted(scenario_id(doc.provenance.model_dump(mode="json")) for doc in documents(root)
                          if len(doc.nodes) >= nodes and configuration_metrics(doc)["max_load"] >= load)
        return [row[0] for row in connection.execute(
            "SELECT id FROM catalog WHERE nodes >= ? AND max_load >= ? ORDER BY id", [nodes, load]).fetchall()]

    def get(sid, key, row, identity):
        if mode == "archive":
            return load_configuration(root, key, row, identity)
        if mode == "hybrid":
            address = connection.execute("SELECT archive, row_index, scenario FROM catalog WHERE id=?", [sid]).fetchone()
            return load_configuration(root, *address)
        values = connection.execute("""SELECT t.nodes, t.links, r.routes, p.capacities, p.provenance, p.flows
              FROM catalog c JOIN read_parquet(?) p USING (id)
              JOIN read_parquet(?) t ON t.id = c.topology JOIN read_parquet(?) r ON r.id = c.routing
              WHERE c.id=?""", [
                  str(output / name) for name in ("configurations.parquet", "topologies.parquet", "routings.parquet")
              ] + [sid]).fetchone()
        return reconstruct(**dict(zip(("nodes", "links", "routes", "capacities", "provenance", "flows"),
                                      map(json.loads, values), strict=True)))

    cohort = []
    source_bytes = 0
    for key, archive, members, rows in demonstration_rows(root):
        source_bytes += archive.stat().st_size
        for row in rows:
            identity = members["input_files.txt"][row].split(";")[0]
            sid = scenario_id({"partition": "train", "archive": key, "row": row, "scenario": identity})
            cohort.append((sid, key, row, identity))
    if not cohort:
        raise ValueError("No approved demonstration archives were available.")

    query_seconds, reconstruction_seconds = [], []
    conditions = ((25, 0), (40, 0.8), (30, 1.0))
    search_results, document_digests = {}, {}
    search(*conditions[0])
    get(*cohort[0])
    for _ in range(repeats):
        for condition in conditions:
            tick = perf_counter()
            matches = search(*condition)
            query_seconds.append(perf_counter() - tick)
            search_results[str(condition)] = matches
        for scenario in cohort:
            tick = perf_counter()
            document = get(*scenario)
            reconstruction_seconds.append(perf_counter() - tick)
            document_digests[scenario[0]] = canonical_sha(document.model_dump(mode="json"))
    if connection is not None:
        connection.close()
    files = {file.name: file.stat().st_size for file in output.iterdir() if file.is_file()}
    if sum(files.values()) > CACHE_LIMIT:
        raise RuntimeError("The bounded benchmark exceeded the configured storage budget.")
    return {"mode": mode, "scenarios": len(cohort), "existing_archive_bytes": source_bytes,
            "added_storage_bytes": sum(files.values()), "files": files, "ingest_seconds": round(ingest_seconds, 4),
            "query": distribution(query_seconds), "reconstruction": distribution(reconstruction_seconds),
            "process_peak_bytes": peak_bytes(), "search_matches": {key: len(ids) for key, ids in search_results.items()},
            "search_sha256": canonical_sha(search_results), "configuration_sha256": canonical_sha(document_digests)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("archive", "hybrid", "parquet"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--train-root", type=Path, default=source_root())
    parser.add_argument("--repeats", type=int, choices=range(1, 11), default=3)
    args = parser.parse_args()
    print(json.dumps(run(args.mode, args.output.resolve(), args.train_root, args.repeats), indent=2))


if __name__ == "__main__":
    main()
