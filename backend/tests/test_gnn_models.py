import pytest

torch = pytest.importorskip('torch')
from impacttwin.gnn.models import MODEL_REGISTRY, build_model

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
