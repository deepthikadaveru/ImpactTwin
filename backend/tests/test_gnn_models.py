import pytest
import numpy as np

torch = pytest.importorskip('torch')
from impacttwin.gnn.models import MODEL_REGISTRY, build_model
from impacttwin.gnn.training import _pooled_features

@pytest.mark.parametrize('name', list(MODEL_REGISTRY))
def test_model_forward_and_backward(name):
    torch.manual_seed(7)
    model=build_model(name,in_dim=5,hidden=16,dropout=0.0)
    x=torch.randn(6,5)
    edge=torch.tensor([[0,1,1,2,2,3,3,4,4,5,5,0],[1,0,2,1,3,2,4,3,5,4,0,5]])
    y=model(x,edge)
    assert y.ndim==0 and torch.isfinite(y)
    y.backward()
    assert any(p.grad is not None for p in model.parameters())

@pytest.mark.parametrize('name', list(MODEL_REGISTRY))
def test_model_handles_isolated_nodes(name):
    model=build_model(name,in_dim=3,hidden=8,dropout=0.0)
    y=model(torch.ones(2,3),torch.empty((2,0),dtype=torch.long))
    assert torch.isfinite(y)


def test_route_aware_forest_preserves_global_features_and_uses_configured_graph():
    x = np.arange(5 * 18, dtype=np.float32).reshape(5, 18)
    record = {"x": x, "source": 0, "destination": 3, "route": [0, 1, 3],
              "edge_index": [[0, 1, 4], [1, 3, 0]], "target": 0.5}
    features = _pooled_features(record, route_aware=True)
    assert len(features) == 128
    np.testing.assert_array_equal(features[:36], _pooled_features(record))
    np.testing.assert_array_equal(features[36:54], x[0])
    np.testing.assert_array_equal(features[54:72], x[3])
    np.testing.assert_array_equal(features[72:90], x[[0, 1, 3]].mean(axis=0))
    np.testing.assert_array_equal(features[-2:], [5, 3])
    np.testing.assert_array_equal(features, _pooled_features({**record, "target": 999}, route_aware=True))
