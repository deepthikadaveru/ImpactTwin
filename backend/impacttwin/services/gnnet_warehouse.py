"""Lossless Parquet shards and the checksum-bound GNNet warehouse manifest."""
from base64 import b64decode, b64encode
from contextlib import contextmanager
import gzip
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from shutil import disk_usage
from tarfile import BLOCKSIZE, TarInfo
from zlib import compress, decompress, error as CompressionError

from ..gnn.gnnet import SPLITS
from .dataset_catalog import digest_file
from .gnnet_examples import child_file, configuration_document, reserved_archives

GIB = 1024**3
MAX_TAR_BYTES = 48 * 1024**2
FREE_DISK_FLOOR = 4 * GIB
WAREHOUSE_SCHEMA = 2
PARQUET_LEVEL = 12
MEMBERS = {
    "input_files.txt": "inputs", "traffic.txt": "traffic", "simulationResults.txt": "path_outcomes",
    "linkUsage.txt": "ports_queues", "stability.txt": "stability",
}
TRAIN_KEY = re.compile(r"(25|30|35|40|45|50)/results_\1_\d+-\d+_\d+_\d+\.tar\.gz")
SCHEMA = """
CREATE TABLE IF NOT EXISTS metadata (version INTEGER PRIMARY KEY, protocol_sha VARCHAR NOT NULL);
CREATE TABLE IF NOT EXISTS archives (
    key VARCHAR PRIMARY KEY, source_sha VARCHAR NOT NULL, tar_sha VARCHAR NOT NULL,
    shard_sha VARCHAR NOT NULL, source_bytes BIGINT NOT NULL, rows INTEGER NOT NULL,
    framing BLOB NOT NULL, tail BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS assets (sha VARCHAR PRIMARY KEY, payload BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS archive_assets (
    archive_key VARCHAR NOT NULL, path VARCHAR NOT NULL, sha VARCHAR NOT NULL,
    PRIMARY KEY (archive_key, path)
);
"""


class WarehouseUnavailable(RuntimeError):
    """A published warehouse could not be read."""


def permitted_key(key):
    return bool(TRAIN_KEY.fullmatch(key)) and key not in reserved_archives()


def source_path(root, key):
    if root.name != SPLITS["train"] or root != root.resolve() or not permitted_key(key):
        raise ValueError("Archive is outside the permitted warehouse training scope.")
    path = root / key
    if path != path.resolve():
        raise ValueError("GNNet archive is redirected outside its original path.")
    return path


def inventory(data_root):
    """Names and file sizes only, including for all protected data."""
    output = {}
    for split, folder in SPLITS.items():
        root = data_root / folder
        archive_count = archive_bytes = ancillary_count = ancillary_bytes = reserved_count = reserved_bytes = 0
        for file in root.rglob("*"):
            if not file.is_file():
                continue
            size = file.stat().st_size
            if file.name.endswith(".tar.gz"):
                archive_count += 1
                archive_bytes += size
                if split != "train" or not permitted_key(file.relative_to(root).as_posix()):
                    reserved_count += 1
                    reserved_bytes += size
            else:
                ancillary_count += 1
                ancillary_bytes += size
        package = data_root.parent.parent / f"{folder}.tar.gz"
        output[split] = {
            "archives": archive_count, "archive_bytes": archive_bytes, "ancillary_files": ancillary_count,
            "ancillary_bytes": ancillary_bytes, "excluded_archives": reserved_count, "excluded_archive_bytes": reserved_bytes,
            "outer_package_bytes": package.stat().st_size if package.is_file() else None,
        }
    return output


def split_tar(path):
    """Preserve every tar block and split the five known payloads on exact line boundaries."""
    with gzip.open(path, "rb") as stream:
        data = stream.read(MAX_TAR_BYTES + 1)
    if len(data) > MAX_TAR_BYTES:
        raise ValueError("Archive exceeds the bounded decompression limit.")
    frames, members = [], {}
    position = 0
    while position + BLOCKSIZE <= len(data):
        header = data[position:position + BLOCKSIZE]
        if header == bytes(BLOCKSIZE):
            break
        item = TarInfo.frombuf(header, "utf-8", "surrogateescape")
        position += BLOCKSIZE
        payload_end = position + item.size
        end = position + ((item.size + BLOCKSIZE - 1) // BLOCKSIZE) * BLOCKSIZE
        if payload_end < position or end > len(data):
            raise ValueError("Invalid GNNet archive tar framing.")
        payload = data[position:payload_end]
        column = MEMBERS.get(PurePosixPath(item.name).name) if item.isreg() else None
        frame = {"header": b64encode(header).decode("ascii"), "padding": b64encode(data[payload_end:end]).decode("ascii")}
        if column is not None:
            if column in members:
                raise ValueError(f"Duplicate GNNet archive member {item.name}.")
            members[column] = payload.splitlines(keepends=True)
            frame["column"] = column
        else:
            frame["payload"] = b64encode(payload).decode("ascii")
        frames.append(frame)
        position = end
    tail = data[position:]
    if len(tail) < 2 * BLOCKSIZE or tail[:2 * BLOCKSIZE] != bytes(2 * BLOCKSIZE):
        raise ValueError("GNNet archive has no two-block tar terminator.")
    if members.keys() != set(MEMBERS.values()) or len({len(rows) for rows in members.values()}) != 1:
        raise ValueError("Missing or misaligned source members.")
    return sha256(data).hexdigest(), frames, tail, members


def tar_blocks(frames, tail, members):
    for frame in frames:
        yield b64decode(frame["header"])
        if "column" in frame:
            yield from members[frame["column"]]
        else:
            yield b64decode(frame["payload"])
        yield b64decode(frame["padding"])
    yield tail


def hash_blocks(blocks):
    digest = sha256()
    for block in blocks:
        digest.update(block)
    return digest.hexdigest()


def line(data):
    return data.decode("utf-8").rstrip("\r\n")


def referenced_assets(archive, inputs):
    names = set()
    for reference in map(line, inputs):
        _, graph, route, *override = reference.split(";")
        if len(override) > 1:
            raise ValueError("Invalid GNNet scenario input reference.")
        names.update((("graphs", graph), ("routings", route)))
        if override:
            names.add(("links_bw", override[0]))
    for folder, name in sorted(names):
        asset = child_file(archive.parent / folder, name)
        yield asset.relative_to(archive.parents[1]).as_posix(), asset.read_bytes()


class GnnetWarehouse:
    """A native DuckDB manifest and a Zstandard Parquet shard per approved archive."""

    def __init__(self, root, connection):
        self.root = root
        self.connection = connection

    def manifest(self, key):
        if not permitted_key(key):
            raise ValueError("Archive is outside the permitted warehouse training scope.")
        return self.connection.execute(
            "SELECT source_sha, tar_sha, shard_sha, source_bytes, rows, framing, tail FROM archives WHERE key = ?",
            [key],
        ).fetchone()

    def keys(self):
        return [key for (key,) in self.connection.execute("SELECT key FROM archives ORDER BY key").fetchall()
                if permitted_key(key)]

    def shard(self, key, digest):
        if not permitted_key(key) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Invalid warehouse shard identity.")
        return self.root / "split=train" / f"nodes={key.split('/')[0]}" / f"{digest}.parquet"

    def members(self, key, row=None, *, columns=tuple(MEMBERS.values())):
        entry = self.manifest(key)
        if entry is None:
            raise LookupError("The permitted warehouse archive has not been published.")
        return self.read_shard(self.shard(key, entry[0]), row, columns)

    def read_shard(self, path, row, columns):
        if not columns or set(columns).difference(MEMBERS.values()):
            raise ValueError("Unknown warehouse column.")
        if path.resolve() != path:
            raise ValueError("Warehouse shard path was redirected.")
        filters = "" if row is None else "WHERE row_id = ?"
        args = [str(path)] if row is None else [str(path), row]
        ordering = "ORDER BY row_id" if row is None else ""
        values = self.connection.execute(
            f"SELECT {', '.join(columns)} FROM read_parquet(?) {filters} {ordering}", args,
        ).fetchall()
        if not values:
            raise LookupError("The warehouse scenario row is unavailable.")
        if row is not None:
            return dict(zip(columns, values[0], strict=True))
        return {column: [record[i] for record in values] for i, column in enumerate(columns)}

    def asset(self, key, folder, name):
        if folder not in {"graphs", "routings", "links_bw"} or PurePosixPath(name).name != name or "\\" in name:
            raise ValueError("Invalid warehouse asset identity.")
        if not permitted_key(key):
            raise ValueError("Archive is outside the permitted warehouse training scope.")
        row = self.connection.execute(
            "SELECT a.sha, a.payload FROM archive_assets r JOIN assets a USING (sha) WHERE r.archive_key=? AND r.path=?",
            [key, f"{key.split('/')[0]}/{folder}/{name}"],
        ).fetchone()
        if row is None:
            raise ValueError("A required warehouse asset is missing.")
        try:
            payload = decompress(row[1])
        except CompressionError as exc:
            raise ValueError("A required warehouse asset could not be decompressed.") from exc
        if sha256(payload).hexdigest() != row[0]:
            raise ValueError("A required warehouse asset is missing or failed verification.")
        return payload

    def asset_checksums(self, key):
        if not permitted_key(key):
            raise ValueError("Archive is outside the permitted warehouse training scope.")
        return self.connection.execute(
            "SELECT path, sha FROM archive_assets WHERE archive_key=? ORDER BY path", [key],
        ).fetchall()

    def configuration(self, key, row, *, expected_id=None, inputs=None):
        data = inputs if inputs is not None else self.members(key, row, columns=("inputs", "traffic"))
        return configuration_document(key, row, line(data["inputs"]), line(data["traffic"]),
                                      lambda folder, name: self.asset(key, folder, name), expected_id=expected_id)

    def ingest_archive(self, root, key):
        source = source_path(root, key)
        source_sha = digest_file(source)
        existing = self.manifest(key)
        if existing is not None:
            if existing[0] != source_sha or digest_file(self.shard(key, source_sha)) != existing[2]:
                raise ValueError(f"Source or published shard checksum changed for {key}.")
            for relative, expected in self.asset_checksums(key):
                asset = root / relative
                if asset.resolve() != asset or digest_file(asset) != expected:
                    raise ValueError(f"An original configuration asset changed for {key}.")
            return False
        if disk_usage(self.root).free < FREE_DISK_FLOOR:
            raise OSError("Warehouse ingestion requires 4 GiB free space.")
        tar_sha, frames, tail, members = split_tar(source)
        assets = list(referenced_assets(source, members["inputs"]))
        row_count = len(members["inputs"])
        if not row_count:
            raise ValueError("Expected at least one source scenario.")
        path = self.shard(key, source_sha)
        path.parent.mkdir(parents=True, exist_ok=True)
        pending = path.with_suffix(".pending.parquet")
        if path.resolve() != path or pending.resolve() != pending:
            raise ValueError("Warehouse shard path was redirected.")
        self.connection.execute("CREATE OR REPLACE TEMP TABLE batch (row_id INTEGER, "
                                + ", ".join(f"{name} BLOB" for name in MEMBERS.values()) + ")")
        ordered = [members[name] for name in MEMBERS.values()]
        self.connection.executemany("INSERT INTO batch VALUES (?, ?, ?, ?, ?, ?)",
                                    ((i, *row) for i, row in enumerate(zip(*ordered, strict=True))))
        self.connection.execute(
            f"COPY batch TO ? (FORMAT PARQUET, COMPRESSION ZSTD, COMPRESSION_LEVEL {PARQUET_LEVEL})", [str(pending)])
        readback = self.read_shard(pending, None, tuple(MEMBERS.values()))
        if hash_blocks(tar_blocks(frames, tail, readback)) != tar_sha or digest_file(source) != source_sha:
            raise ValueError("The warehouse readback or original archive checksum changed.")
        shard_sha = digest_file(pending)
        self.connection.begin()
        try:
            pending.replace(path)
            for name, payload in assets:
                sha = sha256(payload).hexdigest()
                self.connection.execute("INSERT INTO assets VALUES (?, ?) ON CONFLICT DO NOTHING",
                                        [sha, compress(payload)])
                self.connection.execute("INSERT INTO archive_assets VALUES (?, ?, ?)", [key, name, sha])
            self.connection.execute("INSERT INTO archives VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                    [key, source_sha, tar_sha, shard_sha, source.stat().st_size, row_count,
                                     compress(json.dumps(frames).encode()), compress(tail)])
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise
        return True

    def restore(self, key, directory):
        """Create a separate legacy-readable train shard with an exact uncompressed tar digest."""
        entry = self.manifest(key)
        if entry is None or digest_file(self.shard(key, entry[0])) != entry[2]:
            raise ValueError("The warehouse archive is missing or has changed.")
        root = directory.resolve() / SPLITS["train"]
        archive = source_path(root, key)
        archive.parent.mkdir(parents=True, exist_ok=True)
        if archive.exists():
            raise FileExistsError(archive)
        members = self.members(key)
        frames, tail = json.loads(decompress(entry[5])), decompress(entry[6])
        if hash_blocks(tar_blocks(frames, tail, members)) != entry[1]:
            raise ValueError("Restored tar stream checksum mismatch.")
        for name, _ in self.asset_checksums(key):
            size, folder, basename = name.split("/")
            asset = child_file(root / size / folder, basename)
            asset.parent.mkdir(parents=True, exist_ok=True)
            payload = self.asset(key, folder, basename)
            if asset.exists():
                if asset.read_bytes() != payload:
                    raise ValueError("A restored configuration asset already exists with different bytes.")
            else:
                with asset.open("xb") as stream:
                    stream.write(payload)
        with archive.open("xb") as target:
            with gzip.GzipFile(fileobj=target, mode="wb", mtime=0) as compressed:
                compressed.writelines(tar_blocks(frames, tail, members))
        with gzip.open(archive, "rb") as stream:
            if hash_blocks(iter(lambda: stream.read(1024**2), b"")) != entry[1]:
                raise ValueError("Restored gzip did not reproduce the original tar stream.")
        return archive


@contextmanager
def open_warehouse(root, *, write=False):
    try:
        import duckdb
    except ImportError as exc:
        raise WarehouseUnavailable("DuckDB is unavailable for the configured warehouse.") from exc
    from .gnnet_examples import RESERVATION

    root = Path(root).resolve()
    if write:
        root.mkdir(parents=True, exist_ok=True)
    manifest = root / "warehouse.duckdb"
    if manifest.resolve() != manifest:
        raise WarehouseUnavailable("Warehouse manifest path was redirected.")
    try:
        with duckdb.connect(str(manifest), read_only=not write,
                            config={"threads": 1, "memory_limit": "192MB"}) as connection:
            if write:
                connection.execute(SCHEMA)
                connection.execute("INSERT INTO metadata SELECT ?, ? WHERE NOT EXISTS (SELECT 1 FROM metadata)",
                                   [WAREHOUSE_SCHEMA, digest_file(RESERVATION)])
            expected = [(WAREHOUSE_SCHEMA, digest_file(RESERVATION))]
            if connection.execute("SELECT version, protocol_sha FROM metadata").fetchall() != expected:
                raise WarehouseUnavailable("Warehouse schema or research reservation checksum differs.")
            yield GnnetWarehouse(root, connection)
    except duckdb.Error as exc:
        raise WarehouseUnavailable("DuckDB could not access the warehouse.") from exc
