"""Train-only target calibration and development scoring for GNNet campaigns."""

import numpy as np
import torch
from torch import nn

from .campaign import TARGETS
from .models import build_model


def fit_calibration(batches):
    count = 0
    total = torch.zeros(18, dtype=torch.float64)
    squares = torch.zeros_like(total)
    labels, masks = [], []
    for x, _, y, valid in batches:
        rows = x.reshape(-1, 18).double()
        count += len(rows)
        total += rows.sum(0)
        squares += rows.square().sum(0)
        labels.append(y)
        masks.append(valid)
    y, valid = torch.cat(labels), torch.cat(masks)
    observed = [y[valid[:, i], i] for i in range(len(TARGETS))]
    positive = observed[2][observed[2] > 0]
    if any(len(v) == 0 for v in observed) or len(positive) in (0, len(observed[2])):
        raise ValueError("Calibration needs all three targets and both loss states")
    transformed = [torch.log1p(v) for v in (*observed[:2], positive)]
    mean = total / count
    return {
        "x_mean": mean.float(), "x_scale": (squares / count - mean.square()).clamp_min(1e-10).sqrt().float(),
        "y_mean": torch.stack([v.mean() for v in transformed]),
        "y_scale": torch.stack([v.std(unbiased=False) for v in transformed]).clamp_min(1e-6),
        "raw_mean": torch.stack([v.mean() for v in observed]),
        "raw_median": torch.stack([v.quantile(.5) for v in observed]),
        "positive_rate": torch.tensor(len(positive) / len(observed[2])),
        "observed": [len(v) for v in observed], "positive": len(positive),
    }


class RouteGRU(nn.Module):
    """Ordered path reference over configured node features, inspired by RouteNet."""

    def __init__(self, hidden):
        super().__init__()
        self.route = nn.GRU(18, hidden, batch_first=True)
        self.head = nn.Linear(hidden, 4)

    def forward(self, x, edges):
        position = x[..., 17].argsort(dim=1)
        ordered = x.gather(1, position[..., None].expand_as(x))
        # Each path shares the same padded node width. Move off-route nodes to
        # the end and take the last on-route state.
        ordered = ordered.gather(1, (ordered[..., 4] <= 0).int().argsort(dim=1, stable=True)[..., None].expand_as(x))
        states, _ = self.route(ordered)
        length = (x[..., 4] > 0).sum(1)
        return self.head(states[torch.arange(len(x), device=x.device), length - 1])


def build_candidate(name, hidden, calibration):
    if name == "RouteGRU":
        model = RouteGRU(hidden)
        output = model.head
    else:
        model = build_model(name, 18, hidden)
        output = nn.Linear(hidden, 4)
        model.head[-1] = output
    nn.init.zeros_(output.weight)
    with torch.no_grad():
        output.bias.zero_()
        output.bias[2] = calibration["positive_rate"].logit()
    return model


def standardized(x, calibration):
    return ((x - calibration["x_mean"]) / calibration["x_scale"]).clamp(-12, 12)


def decode(logits, calibration):
    log_values = logits[:, (0, 1, 3)] * calibration["y_scale"] + calibration["y_mean"]
    regressions = torch.expm1(log_values[:, :2].clamp(-20, 20)).clamp_min(0)
    magnitude = torch.expm1(log_values[:, 2].clamp(max=np.log(2))).clamp_min(0)
    return torch.column_stack((regressions, logits[:, 2].sigmoid() * magnitude))


def objective(logits, y, valid, calibration, columns):
    safe_y = torch.where(valid, y, 0)
    transformed = (safe_y.log1p() - calibration["y_mean"]) / calibration["y_scale"]
    rows = (logits[:, (0, 1, 3)] - transformed).square()
    positive = safe_y[:, 2] > 0
    terms = []
    for col in columns:
        selected = valid[:, col]
        if not selected.any():
            continue
        if col < 2:
            terms.append(rows[selected, col].mean())
            continue
        occurrence = nn.functional.binary_cross_entropy_with_logits(
            logits[selected, 2], positive[selected].float()
        )
        rare = positive & selected
        magnitude = (rows[:, 2] * rare).sum() / rare.sum().clamp_min(1)
        terms.append(occurrence + magnitude)
    if not terms:
        raise ValueError("No labels for candidate objectives")
    return torch.stack(terms).mean()


def forest_features(x):
    """Pool the same configuration features globally, on-route and at endpoints."""
    on_route = x[..., 4:5] > 0
    route_mean = (x * on_route).sum(1) / on_route.sum(1).clamp_min(1)
    return torch.cat((x.mean(1), x.amax(1), route_mean,
                      (x * x[..., 2:3]).sum(1), (x * x[..., 3:4]).sum(1)), dim=1)


def score(pred, y, valid, groups, *, detailed=False):
    delta = (pred - y).numpy()
    y, valid = y.numpy(), valid.numpy()
    if not np.isfinite(delta[valid]).all():
        raise ValueError("Nonfinite prediction error")
    groups = dict(groups, **{"drop:positive": y[:, 2] > 0, "drop:zero": y[:, 2] == 0})
    results = {}
    for group, mask in groups.items():
        results[group] = {}
        for col, target in enumerate(TARGETS):
            if group.startswith("drop:") and col != 2:
                continue
            keep = mask & valid[:, col]
            errors = delta[keep, col]
            if len(errors):
                results[group][target] = {
                    "n": len(errors), "mae": float(np.abs(errors).mean()),
                    "rmse": float(np.sqrt(np.square(errors).mean())), "bias": float(errors.mean()),
                    "p95": float(np.quantile(np.abs(errors), .95)),
                }
                if detailed:
                    actual = y[keep, col].astype(np.float64)
                    residual = errors.astype(np.float64)
                    total = np.square(actual - actual.mean()).sum()
                    denominator = np.abs(actual).sum()
                    results[group][target].update(
                        median_ae=float(np.median(np.abs(residual))),
                        r2=float(1 - np.square(residual).sum() / total) if total else None,
                        wape=float(np.abs(residual).sum() / denominator) if denominator else None,
                    )
    return results


# Provisional development progression. Independent sufficiency and application
# tolerances are separate and cannot be inferred from these ratios.
STRESS = ("over_six_hops", "at_or_above_capacity", "at_least_200_nodes")
LIMITS = {"overall_mae_ratio": .92, "bias_to_baseline_mae": .70, "p95_ratio": 1.12,
          "stress_mae_ratio": 1.12, "drop_balanced_mae_ratio": .98, "minimum_group_paths": 20}
SCALE_LIMITS = {"overall_mae_ratio": .95, "stress_mae_ratio": 1.10, "p95_ratio": 1.10}


def assess(scores, mean_baseline, median_baseline, columns, stress=STRESS):
    checks, objectives = {}, []
    for col in columns:
        name = TARGETS[col]
        actual = scores["core"][name]
        reference = min(mean_baseline["core"][name]["mae"], median_baseline["core"][name]["mae"])
        if col == 2:
            # A zero median can win overall MAE while missing every loss event.
            reference = mean_baseline["core"][name]["mae"]
        ratio = actual["mae"] / max(reference, 1e-9)
        tests = {"overall": ratio <= LIMITS["overall_mae_ratio"],
                 "bias": abs(actual["bias"]) <= LIMITS["bias_to_baseline_mae"] * reference,
                 "tail": actual["p95"] <= LIMITS["p95_ratio"] * mean_baseline["core"][name]["p95"]}
        stress_ratios = []
        for group in stress:
            row = scores.get(group, {}).get(name, {})
            baseline = mean_baseline.get(group, {}).get(name, {})
            supported = row.get("n", 0) >= LIMITS["minimum_group_paths"] and "mae" in baseline
            error_ratio = row["mae"] / max(baseline["mae"], 1e-9) if supported else 1e6
            tests[group] = supported and error_ratio <= LIMITS["stress_mae_ratio"]
            stress_ratios.append(error_ratio)
        if col == 2:
            selected = [scores.get(group, {}).get(name, {}) for group in ("drop:positive", "drop:zero")]
            base = [mean_baseline.get(group, {}).get(name, {}) for group in ("drop:positive", "drop:zero")]
            supported = min(r.get("n", 0) for r in selected + base) >= LIMITS["minimum_group_paths"]
            balanced = sum(r["mae"] for r in selected) / max(sum(r["mae"] for r in base), 1e-9) if supported else 1e6
            tests["balanced_loss_states"] = supported and balanced <= LIMITS["drop_balanced_mae_ratio"]
            ratio = (ratio + balanced) / 2
        objectives.append(.75 * ratio + .25 * max(stress_ratios))
        checks[name] = tests
    return float(np.mean(objectives)), checks


def assess_scale(scores, forest, columns, stress=STRESS):
    checks = {}
    for column in columns:
        name = TARGETS[column]
        core, reference = scores["core"][name], forest["core"][name]
        tests = {"overall": core["mae"] <= SCALE_LIMITS["overall_mae_ratio"] * reference["mae"],
                 "tail": core["p95"] <= SCALE_LIMITS["p95_ratio"] * reference["p95"]}
        for group in (*stress, *(("drop:positive", "drop:zero") if column == 2 else ())):
            actual = scores.get(group, {}).get(name)
            expected = forest.get(group, {}).get(name)
            tests[group] = bool(actual and expected and actual["n"] >= LIMITS["minimum_group_paths"]
                                and actual["mae"] <= SCALE_LIMITS["stress_mae_ratio"] * expected["mae"])
        checks[name] = tests
    return checks
