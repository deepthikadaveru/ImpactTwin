from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import yaml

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


def test_paired_frr_receipt_binds_both_designs_and_validates_goodput(studio):
    from impacttwin.services.paired_lab import configuration_sha256
    from impacttwin.studio_models import TopologyDocument

    baseline = create(studio, size=3)["document"]
    baseline["demands"] = [{"source": "r1", "target": "r3", "mbps": 1, "packet_bytes": 1000}]
    proposal = deepcopy(baseline)
    proposal["demands"][0]["mbps"] = 2
    counter = {"source": "r1", "target": "r3", "packets": 100, "lost_packets": 20, "receiver_mbps": .32,
               "raw": {"sender_packets": 100, "receiver_packets": 80, "receiver_payload_bytes": 80_000,
                       "receiver_window_seconds": 2}}
    def phase(document):
        return {"configuration_sha256": configuration_sha256(TopologyDocument.model_validate(document)),
                "flows": [deepcopy(counter)]}

    receipt = {"format": "impacttwin.frr-outcomes.v1", "duration_seconds": 1,
               "baseline": phase(baseline), "proposed": phase(proposal)}
    payload = {"baseline": baseline, "proposed": proposal, "receipt": receipt}
    url = STUDIO + "/tools/paired-frr-receipt"
    review = studio.post(url, json=payload)
    assert review.status_code == 200, review.text
    assert review.json()["proposed"][0]["drop_fraction"] == .2
    assert review.json()["baseline"][0]["jitter_ms"] is None
    assert studio.post(url, json=payload | {"proposed": baseline}).status_code == 422
    receipt["proposed"]["flows"][0]["receiver_mbps"] = 1
    rejected = studio.post(url, json=payload)
    assert rejected.status_code == 422 and "goodput" in rejected.json()["detail"]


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


def test_gnnet_library_keeps_routes_units_and_revision_isolation(studio):
    from impacttwin.services.gnnet_examples import reserved_archives, source_root

    if not source_root().is_dir():
        pytest.skip("Local GNNet archives are unavailable.")
    catalogue = studio.get(STUDIO + "/examples").json()
    assert [item["nodes"] for item in catalogue] == [25, 25, 35, 50]
    assert all(item["available"] and item["provenance"]["archive"] not in reserved_archives() for item in catalogue)
    url = STUDIO + "/gnnet-25-busy"
    doc = studio.get(url).json()["document"]
    assert doc["format"] == "impacttwin.gnnet.v1" and len(doc["flows"]) == 600
    assert all("cost" not in arc for arc in doc["links"])
    clone = studio.post(url + "/duplicate").json()
    assert studio.get(f"{STUDIO}/{clone['id']}").json()["document"] == doc
    analysis = studio.get(url + "/gnnet-analysis", params={"revision": 1}).json()
    peak = max(analysis["links"], key=lambda arc: arc["offered_load_ratio"])
    assert peak["offered_load_ratio"] == pytest.approx(1.2487602)
    payload = {"revision": 1, "source": peak["source"], "target": peak["destination"],
               "bandwidth": peak["capacity"] / 2}
    review = studio.post(url + "/gnnet-capacity-review", json=payload).json()
    assert review["routing"] == "explicit_routes_preserved"
    assert review["proposed"]["offered_load_ratio"] == pytest.approx(2 * peak["offered_load_ratio"])
    assert len(review["affected_flows"]) == peak["flow_traversals"]
    assert studio.get(url + "/lab-plan", params={"revision": 1}).status_code == 422
    assert studio.post(url + "/gnnet-forecast", json=payload | {"bandwidth": 1,
                       "flow_source": "0", "flow_target": "1"}).status_code in (422, 503)


def test_named_gnnet_alternatives_preserve_revisions_and_calculated_evidence(studio):
    from impacttwin.services.gnnet_examples import source_root

    if not source_root().is_dir():
        pytest.skip("Local GNNet archives are unavailable.")
    example = f"{STUDIO}/gnnet-25-busy"
    project = studio.post(example + "/duplicate").json()
    url = f"{STUDIO}/{project['id']}"
    peak = max(studio.get(url + "/gnnet-analysis", params={"revision": 1}).json()["links"],
               key=lambda arc: arc["offered_load_ratio"])
    payload = {"revision": 1, "source": peak["source"], "target": peak["destination"], "bandwidth": 5000}
    calculated = studio.post(url + "/gnnet-capacity-review", json=payload).json()
    saved = studio.post(url + "/gnnet-alternatives", json=payload | {"name": "Half capacity"})
    assert saved.status_code == 201
    row = saved.json()
    assert row["review"] == calculated and len(row["baseline_sha256"]) == 64
    assert studio.post(url + "/gnnet-alternatives", json=payload | {"name": "Half capacity"}).status_code == 409
    assert studio.get(url).json()["document"] == project["document"]
    assert studio.put(url, json={"revision": 1, "name": project["name"], "document": project["document"]}).status_code == 200
    assert studio.get(url + "/gnnet-alternatives", params={"revision": 2}).json() == []
    assert studio.get(url + "/gnnet-alternatives", params={"revision": 1}).json() == [row]
    assert studio.get(example + "/gnnet-alternatives", params={"revision": 1}).json() == []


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


def test_offline_lab_bundle_uses_only_the_versioned_saved_configuration(studio):
    project = create(studio, size=4)
    url = f"{STUDIO}/{project['id']}"
    lab_url = url + "/lab-plan"
    assert studio.get(lab_url, params={"revision": 1}).json()["status"] == "blocked"
    assert studio.get(lab_url, params={"revision": 1, "download": True}).status_code == 422
    doc = studio.post(STUDIO + "/tools/address", json=project["document"]).json()
    doc["links"][0].update(cost=50, capacity_mbps=12)
    doc["demands"] = [{"source": "r1", "target": "r3", "mbps": 8}]
    assert studio.put(url, json={"revision": 1, "name": "Campus", "document": doc}).status_code == 200
    params = {"revision": 2, "download": True}
    result = studio.get(lab_url, params=params)
    assert result.status_code == 200
    assert result.content == studio.get(lab_url, params=params).content
    assert result.headers["content-type"] == "application/zip"
    with ZipFile(BytesIO(result.content)) as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        assert manifest["project_id"] == project["id"] and manifest["revision"] == 2
        assert manifest["expected_adjacencies"] == 8 and not manifest["deployment_verified"]
        assert len(manifest["limits"]) == 2
        for filename, digest in manifest["sha256"].items():
            assert sha256(bundle.read(filename)).hexdigest() == digest
        topology = yaml.safe_load(bundle.read("topology.clab.yml"))
        assert topology["name"] != "impacttwin"
        assert topology["mgmt"] == {"network": topology["name"] + "-mgmt", "ipv4-subnet": "auto", "ipv6-subnet": "auto"}
        assert topology["topology"]["defaults"] == {"kind": "linux", "image": "impacttwin/frr:1.0"}
        assert topology["topology"]["links"][0]["endpoints"] == ["r1:eth1", "r2:eth1"]
        assert topology["topology"]["nodes"]["r1"]["binds"] == ["frr/configs/r1.conf:/etc/frr/frr.conf:ro"]
        first = bundle.read("frr/configs/r1.conf").decode()
        reverse = bundle.read("frr/configs/r2.conf").decode()
        assert "interface eth1\n ip address 10.64.0.1/30\n ip ospf area 0.0.0.0\n ip ospf cost 50" in first
        assert "interface eth1\n ip address 10.64.0.2/30\n ip ospf area 0.0.0.0\n ip ospf cost 10" in reverse
    assert studio.get(lab_url, params={"revision": 1}).json()["status"] == "blocked"


def test_lab_constraints_keep_unsupported_designs_in_analysis(studio):
    project = create(studio, size=6)
    url = f"{STUDIO}/{project['id']}"
    doc = studio.post(STUDIO + "/tools/address", json=project["document"]).json()
    doc["links"][0].update(reverse_cost=None, source_port="eth0", source_ip="10.255.0.1/30", target_ip="10.255.0.2/30")
    assert studio.put(url, json={"revision": 1, "name": "Campus", "document": doc}).status_code == 200
    result = studio.get(url + "/lab-plan", params={"revision": 2}).json()
    assert result["status"] == "blocked"
    assert len(result["blockers"]) == 4
