from copy import deepcopy

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from impacttwin.db import Base, get_db
from impacttwin.services.studio import router

STUDIO = "/api/studio/projects"


@pytest.fixture
def studio(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'studio.db'}")
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    with TestClient(app) as client:
        yield client
    engine.dispose()


def create(studio, template="ring", size=6):
    response = studio.post(STUDIO, json={"name": "Campus", "template": template, "size": size})
    assert response.status_code == 201, response.text
    return response.json()


def test_project_lifecycle_and_stale_write(studio):
    project = create(studio)
    url = f"{STUDIO}/{project['id']}"
    draft = deepcopy(project["document"])
    draft["nodes"][0].update(name="Distribution", x=231)
    payload = {"revision": 1, "name": "Campus", "document": draft}
    response = studio.put(url, json=payload)
    assert response.status_code == 200
    assert response.json()["revision"] == 2
    assert studio.put(url, json=payload).status_code == 409
    assert studio.get(url).json()["document"] == draft
    assert studio.get(url, params={"revision": 1}).json()["document"] == project["document"]
    assert [item["revision"] for item in studio.get(url + "/versions").json()] == [2, 1]
    assert studio.post(url + "/archive", json={"revision": 2, "name": "Wrong"}).status_code == 409
    assert studio.post(url + "/archive", json={"revision": 2, "name": "Campus"}).status_code == 204
    assert studio.put(url, json=payload | {"revision": 2}).status_code == 409
    assert studio.post(url + "/restore").status_code == 204
    assert studio.get(url).json()["archived"] is False
    clone = studio.post(url + "/duplicate", params={"revision": 1}).json()
    assert clone["id"] != project["id"] and clone["document"] == project["document"]


def test_verified_example_stays_read_only_and_clone_is_independent(studio):
    url = f"{STUDIO}/verified-frr"
    example = studio.get(url).json()
    assert example["example"] and len(example["document"]["links"]) == 6
    assert all(link["source_ip"] and link["target_ip"] for link in example["document"]["links"])
    assert studio.put(url, json={"revision": 1, "name": "Attempt", "document": example["document"]}).status_code == 409
    clone = studio.post(url + "/duplicate").json()
    assert not clone["example"] and clone["document"] == example["document"]


def test_review_calculates_ecmp_and_offered_load_without_guessing(studio):
    project = create(studio)
    url = f"{STUDIO}/{project['id']}"
    baseline = project["document"]
    baseline["demands"] = [{"source": "r1", "target": "r4", "mbps": 8, "packet_bytes": 1200, "protocol": "UDP"}]
    for connection in baseline["links"]:
        connection.update(capacity_mbps=10, reverse_capacity_mbps=10)
    assert studio.put(url, json={"revision": 1, "name": "Campus", "document": baseline}).status_code == 200
    proposed = deepcopy(baseline)
    proposed["links"][0]["cost"] = 50
    payload = {"baseline_revision": 2, "source": "r1", "target": "r4", "proposed": proposed}
    response = studio.post(url + "/review", json=payload)
    assert response.status_code == 200, response.text
    review = response.json()
    assert review["baseline"]["flows"][0]["ecmp"] is True
    assert review["proposed"]["flows"][0]["ecmp"] is False
    for name, expected in (("baseline", None), ("proposed", 0.8)):
        assert next(edge for edge in review[name]["links"] if edge["source"] == "r1"
                    and edge["destination"] == "r6")["offered_load_ratio"] == expected
    assert review["affected_flow_pairs"] == [["r1", "r4"]]
    assert review["prediction"]["status"] == "abstained"
    assert review["prediction"]["lab_prediction"] is None
    deleted = studio.post(url + "/review", json=payload | {"proposed": {}}).json()
    assert deleted["proposed"]["strong_components"] == []
    assert deleted["proposed"]["flows"] == []
    proposed["demands"] = []
    removed_demand = studio.post(url + "/review", json=payload | {
        "source": "r2", "target": "r4", "proposed": proposed,
    }).json()
    route = next(flow for flow in removed_demand["proposed"]["flows"] if flow["source"] == "r1")
    assert route["reachable"] and route["configured_demand"] == 0


def test_large_analysis_canvas_is_not_a_lab_deployment(studio):
    project = create(studio, "hierarchical", 120)
    document = project["document"]
    assert len(document["nodes"]) == 120 and len(document["links"]) == 119
    response = studio.post(f"{STUDIO}/{project['id']}/review", json={
        "baseline_revision": 1, "source": "r1", "target": "r120", "proposed": document,
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["proposed"]["flows"][0]["reachable"]
    assert len(result["proposed"]["strong_components"][0]) == 120
    assert result["affected_links"] == []
    assert result["prediction"]["status"] == "abstained"


def test_addressing_and_import_validate_configuration(studio):
    doc = create(studio)["document"]
    doc["links"][0].update(source_ip="10.64.0.1/29", target_ip="10.64.0.2/29")
    addressed = studio.post(STUDIO + "/tools/address", json=doc).json()
    assert addressed["links"][0]["source_ip"] == "10.64.0.1/29"
    assert addressed["links"][1]["source_ip"] == "10.64.0.9/30"
    addressed["links"][2].update(source_ip="10.64.0.1/30", target_ip="10.64.0.2/30")
    assert studio.post(STUDIO, json={"name": "Overlap", "document": addressed}).status_code == 422
    doc["links"][1]["source"] = "unlisted"
    assert studio.post(STUDIO, json={"name": "Bad connection", "document": doc}).status_code == 422
    xml = ('<graphml xmlns="http://graphml.graphdrawing.org/xmlns">'
           '<key id="cost" for="edge" attr.name="cost" attr.type="int"/>'
           '<graph edgedefault="directed"><node id="A"/><node id="B"/><node id="C"/>'
           '<edge source="A" target="B"><data key="cost">7</data></edge>'
           '<edge source="B" target="A"><data key="cost">19</data></edge>'
           '<edge source="B" target="C"/></graph></graphml>')
    result = studio.post(STUDIO + "/import-graphml", json={"name": "Imported", "xml": xml})
    assert result.status_code == 201, result.text
    first, second = result.json()["document"]["links"]
    assert (first["cost"], first["reverse_cost"], second["reverse_cost"]) == (7, 19, None)
    assert studio.post(STUDIO + "/import-graphml", json={"name": "Unsupported",
                      "xml": "<!DOCTYPE graphml>" + xml}).status_code == 422
