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


def test_chebnet_shared_operator_matches_independent_layers():
    model = build_model("ChebNet", in_dim=3, hidden=8, dropout=0)
    x = torch.randn(5, 3)
    edges = torch.tensor([[0, 1, 2, 3], [1, 3, 0, 2]])
    h = model.c2(model.c1(x, edges), edges)
    expected = model.head(torch.cat([h.mean(0), h.max(0).values])).reshape(())
    torch.testing.assert_close(model(x, edges), expected, rtol=0, atol=0)


def test_graphsage_shared_topology_batch_matches_outputs_and_gradients():
    model = build_model("GraphSAGE", in_dim=3, hidden=8, dropout=0)
    x = torch.randn(4, 5, 3)
    edges = torch.tensor([[0, 1, 2, 3], [1, 3, 0, 2]])
    batched = model(x, edges)
    individual = torch.stack([model(path, edges) for path in x])
    torch.testing.assert_close(batched, individual)
    params = tuple(model.parameters())
    batched_grads = torch.autograd.grad(batched.square().mean(), params)
    individual_grads = torch.autograd.grad(individual.square().mean(), params)
    for left, right in zip(batched_grads, individual_grads, strict=True):
        torch.testing.assert_close(left, right)


def test_development_scores_use_separate_rows_and_partial_update_window(tmp_path, monkeypatch):
    from impacttwin.gnn import training

    monkeypatch.setattr(training, "MODEL_REGISTRY", {"GraphSAGE": MODEL_REGISTRY["GraphSAGE"]})

    def row(split, scenario):
        return {"split": split, "sample_id": f"{split}:setting/2:archive:{scenario}:0:1",
                "topology_id": split, "x": [[0.0, 1.0], [1.0, 0.0]], "edge_index": [[0], [1]],
                "target": float(scenario), "target_name": "delay", "target_unit": "sim"}

    fit = [row("train", n) for n in (1, 2, 3)]
    checkpoint = [row("validation", 4)]
    development = [{**row("validation", 5), "development_slices": ["core"]}]
    reports = training.compare_models(fit, tmp_path, epochs=1, hidden=4, validation_records=checkpoint,
                                      development_records=development, paths_per_update=2)
    gnn = next(report for report in reports if report["model"] == "GraphSAGE")
    assert gnn["score_split"] == "expanded_development"
    assert gnn["fit_records"] == 3 and gnn["validation_records"] == gnn["score_records"] == 1
    assert gnn["loss_history"][0]["optimizer_updates"] == 2
    assert gnn["validation_breakdown"]["development_slice"]["core"]["records"] == 1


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
