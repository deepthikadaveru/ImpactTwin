import numpy as np
import pytest

from impacttwin.gnn.load_loss import LoadLossPredictor


def test_load_curve_is_monotone_and_abstains_beyond_support():
    load = np.repeat([.2, .4, .6, .9, 1.1, 1.4], [25, 25, 1, 25, 25, 25])
    fraction = np.clip(load - .85, 0, 1)
    model = LoadLossPredictor.fit(load, fraction, np.full(len(load), 5), np.full(len(load), 50))
    pred, flags = model.predict([.3, .65, .95, 1.2, 1.5, np.nan], [5, 5, 6, 5, 5, 5], [50, 50, 200, 50, 50, 50])
    assert np.all(np.diff(pred[np.isfinite(pred)]) >= 0)
    assert np.isnan(pred[[1, 4, 5]]).all()
    assert flags["sparse_load_band"][1]
    assert flags["outside_load_range"][4]
    assert flags["unseen_route_length"][2]
    assert flags["unseen_node_count"][2]


def test_loss_fit_refuses_invalid_labels_and_misaligned_rows():
    with pytest.raises(ValueError):
        LoadLossPredictor.fit([0, 1], [0, 2], [3, 3], [30, 30])
    with pytest.raises(ValueError):
        LoadLossPredictor.fit([0, 1], [0, .2], [3], [30, 30])
