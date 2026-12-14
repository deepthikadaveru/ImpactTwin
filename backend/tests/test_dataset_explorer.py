from contextlib import contextmanager

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session

from impacttwin.dataset_models import DatasetArchive, DatasetCollectionScenario, DatasetOutcome
from impacttwin.db import Base, get_db
from impacttwin.gnn.gnnet_audit import _archive_members
from impacttwin.services import dataset_catalog as catalog, dataset_explorer as explorer, gnnet_examples, studio

API = "/api/dataset-explorer"


@contextmanager
def api(database):
    engine = create_engine(database)
    app = FastAPI()
    app.include_router(explorer.router)
    app.include_router(studio.router)

    def sessions():
        with Session(engine, autoflush=False) as db:
            yield db

    app.dependency_overrides[get_db] = sessions
    with TestClient(app) as client:
        yield engine, client
    engine.dispose()


def test_protected_paths_are_rejected_before_archive_io(monkeypatch, tmp_path):
    key = gnnet_examples.DEMO_ARCHIVES[0]
    monkeypatch.setattr(gnnet_examples, "reserved_archives", lambda: {key})
    monkeypatch.setattr(gnnet_examples, "_archive_members", lambda *_: pytest.fail("Protected archive opened"))
    for folder, archive in (("gnnet-ch21-dataset-train", key),
                            ("gnnet-ch21-dataset-test-with-labels", gnnet_examples.DEMO_ARCHIVES[1]),
                            ("gnnet-ch21-dataset-train", "../" + key)):
        with pytest.raises(ValueError, match="outside the approved"):
            gnnet_examples.load_configuration(tmp_path / folder, archive, 0)


def test_actual_archive_catalog_and_blind_boundary_survive_restart(tmp_path, monkeypatch):
    root = gnnet_examples.source_root()
    key = gnnet_examples.DEMO_ARCHIVES[0]
    if not (root / key).is_file():
        pytest.skip("Requires the approved local 25-node training archive")
    monkeypatch.setattr(catalog, "DEMO_ARCHIVES", (key,))
    database = f"sqlite:///{tmp_path / 'catalog.db'}"
    with api(database) as (engine, client):
        Base.metadata.create_all(engine)
        with Session(engine, autoflush=False) as db:
            first = catalog.ingest(db, root)
            db.commit()
            repeat = catalog.ingest(db, root)
            db.commit()
        assert first["selected"] == first["inserted"] >= 3
        assert repeat["inserted"] == 0

        inventory = client.get(API + "/inventory").json()
        assert inventory["catalogued_topologies"] < first["inserted"]
        assert inventory["catalogued_active_flows"] == first["active_flows"]
        assert inventory["splits"][-1]["access"] == "protected"
        query = {"node_count": 25, "q": "results_25", "min_hops": 1, "seed": 42, "limit": 1}
        response = client.get(API + "/scenarios", params=query).json()
        assert response["total"] == first["inserted"]
        assert response == client.get(API + "/scenarios", params=query).json()
        second = client.get(API + "/scenarios", params=query | {"offset": 1}).json()
        assert second["items"][0]["id"] != response["items"][0]["id"]
        selected = response["items"][0]
        assert client.get(API + "/scenarios", params={"topology": selected["topology_id"]}).json()["total"] >= 1
        assert client.get(API + "/scenarios", params={"node_count": 50}).json()["total"] == 0
        assert client.get(API + "/scenarios", params={"min_hops": 8, "max_hops": 3}).status_code == 422
        scenario_url = f"{API}/scenarios/{selected['id']}"
        original = gnnet_examples.load_configuration(root, key, selected["provenance"]["row"])
        config = client.get(scenario_url).json()
        assert config["document"] == original.model_dump(mode="json")
        assert client.get(scenario_url + "/preview").json()["nodes"] == config["document"]["nodes"]
        assert "outcomes" not in config and "actuals" not in config
        raw = _archive_members(root / key, ("simulationResults.txt",))["simulationResults.txt"][original.provenance.row]
        path = next(flow for flow in original.flows if flow.offered_rate > 0)
        source, target = path.route[0], path.route[-1]
        fields = raw.split("|", 1)[1].split(";")[int(source) * 25 + int(target)].split(",")
        with Session(engine) as db:
            actual = db.get(DatasetOutcome, (selected["id"], source, target))
            assert actual.delay == float(fields[3])
            assert actual.delay_variance == float(fields[10])
            assert actual.drop_fraction == float(fields[2]) / float(fields[1])
            actual.delay_variance = None
            db.commit()

        def forbid_outcomes(connection, cursor, statement, parameters, context, many):
            assert "dataset_outcome" not in statement.lower()
            assert "dataset_port_outcome" not in statement.lower()

        def model_probe(document):
            assert document == original
            return {"outputs": [{"architecture": name, "checkpoint_sha256": str(i) * 64,
                                 "flows": [{"source": source, "target": target,
                                            "targets": dict.fromkeys(explorer.TARGETS, 0.0)}]}
                                for i, name in enumerate(explorer.gnnet_forecast.ARCHITECTURES)]}

        monkeypatch.setattr(explorer.gnnet_forecast, "predict_configuration", model_probe)
        event.listen(engine, "before_cursor_execute", forbid_outcomes)
        assert client.post(API + "/runs/missing/reveal").status_code == 404
        predicted = client.post(scenario_url + "/predictions")
        assert predicted.status_code == 201, predicted.text
        run = predicted.json()
        assert run["comparison"] is None
        assert client.get(API + "/runs").json()["total"] == 1
        project = client.post(scenario_url + "/projects", json={"name": "Real demonstration"})
        assert project.status_code == 201
        project_key = project.json()["id"]
        event.remove(engine, "before_cursor_execute", forbid_outcomes)

        with Session(engine) as db:
            assert db.scalar(select(func.count(DatasetCollectionScenario.scenario_id))) == first["inserted"]
            archive = db.get(DatasetArchive, key)
            archive.split_id = "test-with-labels"
            db.commit()
        assert client.get(scenario_url).status_code == 404
        assert client.get(API + "/runs").json()["total"] == 0
        assert client.post(f"{API}/runs/{run['id']}/reveal").status_code == 404
        with Session(engine) as db:
            archive = db.get(DatasetArchive, key)
            archive.split_id = "train"
            db.commit()

    with api(database) as (_, client):
        saved = f"{API}/runs/{run['id']}"
        assert client.get(saved).json() == run
        assert client.get(f"/api/studio/projects/{project_key}").json()["document"] == config["document"]
        result = client.post(saved + "/reveal").json()
        metrics = result["comparison"]["models"][0]["metrics"]
        comparison = result["comparison"]
        raw_ports = _archive_members(root / key, ("linkUsage.txt",))["linkUsage.txt"][original.provenance.row]
        port = comparison["directed_port_actuals"][0]
        raw_port = raw_ports.split(";")[int(port["source"]) * 25 + int(port["target"])].split(",")
        assert port["port_utilization"] == float(raw_port[0])
        assert port["queue_maximum_occupancy"] == float(raw_port[6])
        assert metrics["delay"]["scored"] == 1
        assert metrics["delay"]["mean_signed_error"] == -float(fields[3])
        assert metrics["delay_variance"]["scored"] == 0
        assert metrics["delay_variance"]["mae"] is None
        assert client.post(saved + "/reveal").json() == result
