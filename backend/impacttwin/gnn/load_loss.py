"""Train-only drop-fraction curve for configured maximum path load."""

from dataclasses import dataclass

import numpy as np
from sklearn.isotonic import IsotonicRegression


LOAD_BOUNDS = np.array([.5, .8, 1.0])


@dataclass(frozen=True)
class LoadLossPredictor:
    loads: tuple[float, ...]
    fractions: tuple[float, ...]
    counts: tuple[int, ...]
    max_hops: int
    node_range: tuple[int, int]

    @classmethod
    def fit(cls, load, fraction, hops, nodes):
        load, fraction, hops, nodes = map(np.asarray, (load, fraction, hops, nodes))
        if load.ndim != 1 or any(values.shape != load.shape for values in (fraction, hops, nodes)):
            raise ValueError("Expected aligned one-dimensional observed paths")
        if (len(load) < 2 or np.any(~np.isfinite(load) | (load < 0))
                or np.any(~np.isfinite(fraction) | (fraction < 0) | (fraction > 1))
                or np.any(~np.isfinite(hops) | (hops < 1)) or np.any(~np.isfinite(nodes) | (nodes < 2))
                or np.ptp(load) <= 0):
            raise ValueError("Expected finite configured loads and drop fractions within [0, 1]")
        curve = IsotonicRegression(y_min=0, y_max=1).fit(load, fraction)
        counts = np.bincount(np.searchsorted(LOAD_BOUNDS, load, side="right"), minlength=4)
        return cls(tuple(curve.X_thresholds_.tolist()), tuple(curve.y_thresholds_.tolist()),
                   tuple(counts.tolist()), int(max(hops)), (int(min(nodes)), int(max(nodes))))

    def predict(self, load, hops, nodes):
        load, hops, nodes = np.broadcast_arrays(load, hops, nodes)
        bins = np.searchsorted(LOAD_BOUNDS, load, side="right")
        unsupported = {
            "outside_load_range": ~np.isfinite(load) | (load < self.loads[0]) | (load > self.loads[-1]),
            "sparse_load_band": np.asarray(self.counts)[bins] < 20,
            "unseen_route_length": ~np.isfinite(hops) | (hops < 1) | (hops > self.max_hops),
            "unseen_node_count": ~np.isfinite(nodes) | (nodes < self.node_range[0]) | (nodes > self.node_range[1]),
        }
        available = ~(unsupported["outside_load_range"] | unsupported["sparse_load_band"])
        estimates = np.where(available, np.interp(load, self.loads, self.fractions), np.nan)
        return estimates, unsupported
