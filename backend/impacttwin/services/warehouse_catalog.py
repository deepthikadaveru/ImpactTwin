"""Project permitted warehouse configurations into the existing search index."""
from contextlib import contextmanager

from fastapi import HTTPException

from ..config import settings
from ..dataset_models import DatasetArchive, DatasetCollectionScenario
from .dataset_catalog import (
    WAREHOUSE_COLLECTION, configuration_metrics, configuration_parts, digest_file, initialize_catalog,
    register_archive, register_scenario,
)
from .gnnet_warehouse import WarehouseUnavailable, line, open_warehouse


def index_warehouse(db, warehouse):
    initialize_catalog(db)
    counts = {"archives": 0, "scenarios": 0, "inserted": 0}
    for key in warehouse.keys():
        checksum, _, shard_sha, size, rows, _, _ = warehouse.manifest(key)
        if digest_file(warehouse.shard(key, checksum)) != shard_sha:
            raise ValueError(f"Warehouse shard checksum changed for {key}.")
        members = warehouse.members(key, columns=("inputs", "traffic", "stability"))
        register_archive(db, key, checksum, size)
        counts["archives"] += 1
        for i, state in enumerate(members["stability"]):
            if line(state).split(";")[2].strip() != "OK":
                continue
            document = warehouse.configuration(key, i, inputs={column: values[i] for column, values in members.items()})
            if register_scenario(db, configuration_parts(document), configuration_metrics(document),
                                 key, i, WAREHOUSE_COLLECTION):
                counts["inserted"] += 1
            counts["scenarios"] += 1
        if len(members["inputs"]) != rows:
            raise ValueError(f"Warehouse row count changed for {key}.")
    return counts


@contextmanager
def scenario_warehouse(db, row):
    if not settings.gnnet_warehouse_dir:
        yield None
        return
    try:
        with open_warehouse(settings.gnnet_warehouse_dir) as warehouse:
            entry = warehouse.manifest(row.archive_key)
            if entry is None:
                if db.get(DatasetCollectionScenario, (WAREHOUSE_COLLECTION, row.id)):
                    raise HTTPException(503, "The indexed warehouse shard is unavailable.")
                yield None
                return
            if entry[0] != db.get(DatasetArchive, row.archive_key).sha256:
                raise HTTPException(503, "The warehouse shard and application index disagree on source identity.")
            yield warehouse
    except (WarehouseUnavailable, OSError, LookupError, ValueError) as exc:
        raise HTTPException(503, "The configured warehouse data is unavailable or failed verification.") from exc
