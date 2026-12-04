from fastapi.testclient import TestClient
from impacttwin.main import app
def test_health():
 with TestClient(app) as c: assert c.get('/api/health').json()['status']=='ok'
def test_topology():
 with TestClient(app) as c: assert len(c.get('/api/topology').json()['nodes'])==5
