from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from impacttwin.config import settings
from impacttwin.dataset_models import DatasetFlow, DatasetOutcome, DatasetPortOutcome
from impacttwin.db import Base
from impacttwin.gnn.gnnet_audit import iter_archive
from impacttwin.services import gnnet_warehouse as storage
from impacttwin.services.gnnet_examples import DEMO_ARCHIVES, load_configuration, source_root
from impacttwin.services.warehouse_catalog import index_warehouse
from test_dataset_explorer import API, api, explorer


KEY = DEMO_ARCHIVES[0]


def test_inventory_and_warehouse_reject_protected_content(monkeypatch, tmp_path):
    train = tmp_path / storage.SPLITS["train"]
    train.mkdir()
    test = tmp_path / storage.SPLITS["test-with-labels"] / Path(KEY).parent
    test.mkdir(parents=True)
    (test / Path(KEY).name).write_text("protected file, content must stay unread")
    monkeypatch.setattr(storage, "reserved_archives", lambda: {KEY})
    monkeypatch.setattr(storage, "split_tar", lambda *_: pytest.fail("A protected shard was opened"))
    assert storage.inventory(tmp_path)["test-with-labels"]["excluded_archives"] == 1
    warehouse = storage.GnnetWarehouse(tmp_path / "warehouse", None)
    for root, key in ((train, KEY), (test.parent, KEY), (train, "../" + KEY)):
        with pytest.raises(ValueError, match="outside the permitted"):
            warehouse.ingest_archive(root, key)
    with pytest.raises(ValueError, match="outside the permitted"):
        warehouse.members(KEY, 0)


def test_warehouse_recovers_unpublished_shard_and_restores_legacy_reader(tmp_path, monkeypatch):
    pytest.importorskip("duckdb")
    root = source_root()
    if not (root / KEY).is_file():
        pytest.skip("Requires the approved local training archive")
    destination = tmp_path / "warehouse"
    original_replace = Path.replace

    def interrupt_publish(self, target):
        original_replace(self, target)
        raise OSError("Interruption after shard publication")

    with storage.open_warehouse(destination, write=True) as warehouse:
        with monkeypatch.context() as patch:
            patch.setattr(Path, "replace", interrupt_publish)
            with pytest.raises(OSError, match="Interruption"):
                warehouse.ingest_archive(root, KEY)
        assert warehouse.manifest(KEY) is None
    assert len(list(destination.rglob("*.parquet"))) == 1
    with storage.open_warehouse(destination, write=True) as warehouse:
        assert warehouse.ingest_archive(root, KEY)
        assert warehouse.ingest_archive(root, KEY) is False
    with storage.open_warehouse(destination) as warehouse:
        restored = warehouse.restore(KEY, tmp_path / "restore")
        assert warehouse.configuration(KEY, 11) == load_configuration(root, KEY, 11)
    meta, expected = next(iter_archive(root / KEY, root, {11}, training_inputs=True))
    actual_meta, actual = next(iter_archive(restored, restored.parents[1], {11}, training_inputs=True))
    assert meta == actual_meta
    for field in ("index", "traffic_rows", "target_rows", "capacity", "link_load_ratio"):
        np.testing.assert_array_equal(actual[field], expected[field])


def test_blind_warehouse_api_selects_outcomes_only_on_reveal(tmp_path, monkeypatch):
    pytest.importorskip("duckdb")
    root = source_root()
    if not (root / KEY).is_file():
        pytest.skip("Requires the approved local training archive")
    destination = tmp_path / "warehouse"
    with storage.open_warehouse(destination, write=True) as warehouse:
        assert warehouse.ingest_archive(root, KEY)
    monkeypatch.setattr(settings, "gnnet_warehouse_dir", str(destination))
    database = f"sqlite:///{tmp_path / 'studio.db'}"
    expected = load_configuration(root, KEY, 11)
    first = expected.flows[0]
    observed = []
    with api(database) as (engine, client):
        Base.metadata.create_all(engine)
        with Session(engine, autoflush=False) as db, storage.open_warehouse(destination) as warehouse:
            assert index_warehouse(db, warehouse)["inserted"] == 25
            db.commit()
            assert index_warehouse(db, warehouse)["inserted"] == 0
            for table in (DatasetFlow, DatasetOutcome, DatasetPortOutcome):
                assert db.scalar(select(func.count()).select_from(table)) == 0

        original_members = storage.GnnetWarehouse.members

        def observe(self, key, row=None, *, columns=tuple(storage.MEMBERS.values())):
            observed.extend(columns)
            return original_members(self, key, row, columns=columns)

        def predict(document):
            assert document == expected
            assert "path_outcomes" not in observed and "ports_queues" not in observed
            return {"outputs": [{"architecture": "GraphSAGE", "checkpoint_sha256": "a" * 64,
                                 "flows": [{"source": first.route[0], "target": first.route[-1],
                                            "targets": dict.fromkeys(explorer.TARGETS, 0.0)}]}]}

        monkeypatch.setattr(storage.GnnetWarehouse, "members", observe)
        monkeypatch.setattr(explorer.gnnet_forecast, "predict_configuration", predict)
        assert client.get(API + "/scenarios", params={"split": "test-with-labels"}).json()["total"] == 0
        query = {"split": "train", "node_count": 25, "seed": 42, "limit": 25}
        result = client.get(API + "/scenarios", params=query).json()
        assert result == client.get(API + "/scenarios", params=query).json()
        assert result["total"] == 25
        row = next(item for item in result["items"] if item["provenance"]["row"] == 11)
        url = f"{API}/scenarios/{row['id']}"
        document = client.get(url).json()
        assert document["storage"] == "warehouse" and document["document"] == expected.model_dump(mode="json")
        assert client.get(url + "/preview").json()["nodes"] == document["document"]["nodes"]
        assert client.post(url + "/projects", json={"name": "Warehouse import"}).status_code == 201
        prediction = client.post(url + "/predictions")
        assert prediction.status_code == 201, prediction.text
        assert prediction.json()["comparison"] is None
        run = f"{API}/runs/{prediction.json()['id']}"
        compared = client.post(run + "/reveal").json()
        assert len(compared["comparison"]["actuals"]) == 600
        assert compared["comparison"]["models"][0]["metrics"]["delay"]["scored"] == 1
        assert len(compared["comparison"]["directed_port_actuals"]) == 112
        assert client.get(run).json() == compared
        assert observed[-2:] == ["path_outcomes", "ports_queues"]
        monkeypatch.setattr(settings, "gnnet_warehouse_dir", "")
        assert client.get(url).status_code == 404
