"""Data-only scenario cache for capped enriched GNNet samples."""

import gzip
import json
from itertools import groupby
from pathlib import Path

import numpy as np


_NODE_COLUMNS = [0, 1, 8, 9, 10, 11, 12, 13, 14]
_PATH_COLUMNS = [5, 6, 7, 15, 16]


def write_scenario_cache(path, records):
    """Write one compressed data record per sampled scenario."""
    with gzip.open(path, "xt", encoding="utf-8") as stream:
        for _, group in groupby(records, key=lambda row: row["sample_id"].rsplit(":", 2)[0]):
            first = next(group)
            shared = {key: first[key] for key in ("topology_id", "edge_index", "target_name",
                                                  "target_unit", "data_origin", "split")}
            static = np.asarray(first["x"], dtype=np.float32)[:, _NODE_COLUMNS]
            paths = []
            for row in (first, *group):
                features = np.asarray(row["x"], dtype=np.float32)
                if not np.array_equal(static, features[:, _NODE_COLUMNS]):
                    raise ValueError(f"Scenario node features differ at {row['sample_id']}")
                path_fields = {key: row[key] for key in ("sample_id", "source", "destination", "route", "target")}
                paths.append({**path_fields, "path_features": features[0, _PATH_COLUMNS].tolist()})
            payload = {"version": 1, "shared": shared, "nodes": static.tolist(), "paths": paths}
            stream.write(json.dumps(payload, separators=(",", ":"), allow_nan=False) + "\n")


def read_scenario_cache(path):
    """Materialize enriched records one scenario at a time."""
    with gzip.open(Path(path), "rt", encoding="utf-8") as stream:
        for line in stream:
            scenario = json.loads(line)
            if scenario["version"] != 1:
                raise ValueError("Unsupported GNNet scenario cache version.")
            nodes = np.asarray(scenario["nodes"], dtype=np.float32)
            for record in scenario["paths"]:
                x = np.zeros((len(nodes), 18), dtype=np.float32)
                x[:, _NODE_COLUMNS] = nodes
                x[:, _PATH_COLUMNS] = record.pop("path_features")
                x[record["source"], 2] = 1
                x[record["destination"], 3] = 1
                route = record["route"]
                x[route, 4] = 1
                x[:, 17] = -1
                for index, node in enumerate(route):
                    x[node, 17] = index / (len(route) - 1)
                yield {**scenario["shared"], **record, "x": x.tolist()}
