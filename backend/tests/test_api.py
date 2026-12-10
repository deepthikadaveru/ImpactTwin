from fastapi.testclient import TestClient
from impacttwin.main import app
def test_health():
 with TestClient(app) as c: assert c.get('/api/health').json()['status']=='ok'
def test_topology():
 with TestClient(app) as c: assert len(c.get('/api/topology').json()['nodes'])==5


def test_read_only_network_comparison_reports_partition_and_rejects_unknown_policy():
    common = {"nodes": ["a", "b"], "flows": [{"source": "a", "destination": "b", "demand": 2}]}
    baseline = {**common, "links": [{"source": "a", "destination": "b", "capacity": 4, "cost": 1}]}
    proposed = {**common, "links": []}
    with TestClient(app) as client:
        response = client.post("/api/network/compare", json={"baseline": baseline, "proposed": proposed})
        assert response.status_code == 200
        result = response.json()
        assert result["baseline"]["links"][0]["offered_load_ratio"] == .5
        assert result["proposed"]["strong_components"] == [["a"], ["b"]]
        assert result["affected_flow_pairs"] == [["a", "b"]]
        assert not result["proposed"]["flows"][0]["reachable"]
        invalid = client.post("/api/network/compare", json={
            "baseline": {**baseline, "routing_policy": "multi_area"}, "proposed": proposed,
        })
        assert invalid.status_code == 422
