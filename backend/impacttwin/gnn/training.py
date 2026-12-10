"""Topology-held-out graph regression with leakage-safe preprocessing and baselines."""
from __future__ import annotations

import json
import random
from bisect import bisect_right
from pathlib import Path
from time import perf_counter_ns

import joblib
import numpy as np
import torch
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit

from .models import MODEL_REGISTRY, build_model
from .gnnet_audit import LOAD_BANDS


def load_jsonl(path):
    records = []
    target_metadata = set()
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no} is invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line_no} must be a JSON object.")
        missing = [key for key in ("x", "edge_index", "target", "topology_id") if key not in row]
        if missing:
            raise ValueError(f"{path}:{line_no} missing required fields: {missing}")
        try:
            x = np.asarray(row["x"], dtype=np.float32)
            edge_index = np.asarray(row["edge_index"], dtype=np.int64)
            target = float(row["target"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{line_no} contains non-numeric graph data.") from exc
        if x.ndim != 2 or not x.shape[0] or not x.shape[1]:
            raise ValueError(f"{path}:{line_no} x must be a non-empty [nodes, features] matrix.")
        if edge_index.size == 0:
            edge_index = np.empty((2, 0), dtype=np.int64)
        if edge_index.ndim != 2 or edge_index.shape[0] != 2:
            raise ValueError(f"{path}:{line_no} edge_index must have shape [2, edges].")
        if edge_index.size and (edge_index.min() < 0 or edge_index.max() >= len(x)):
            raise ValueError(f"{path}:{line_no} edge index is outside the node range.")
        if not np.isfinite(x).all() or not np.isfinite(target):
            raise ValueError(f"{path}:{line_no} contains NaN or infinite values.")
        topology_id = str(row["topology_id"]).strip()
        if not topology_id:
            raise ValueError(f"{path}:{line_no} topology_id cannot be empty.")
        target_name = str(row.get("target_name", "target"))
        target_unit = str(row.get("target_unit", "unspecified"))
        target_metadata.add((target_name, target_unit))
        records.append({
            "x": x, "edge_index": edge_index, "target": target,
            "topology_id": topology_id, "sample_id": str(row.get("sample_id", line_no)),
            "target_name": target_name, "target_unit": target_unit,
        })
    if len(target_metadata) > 1:
        raise ValueError("All records in one training run must use the same target_name and target_unit.")
    if len(records) < 4:
        raise ValueError("Need at least four graph records for train/test evaluation.")
    return records


def _tensors(record, device):
    return (
        torch.as_tensor(record["x"], dtype=torch.float32, device=device),
        torch.as_tensor(record["edge_index"], dtype=torch.long, device=device),
        torch.as_tensor(record["target"], dtype=torch.float32, device=device),
    )


def _pooled_features(record, route_aware=False):
    features = record["x"]
    pooled = [features.mean(axis=0), features.max(axis=0)]
    if route_aware:
        route_features = features[record["route"]]
        source, destination = np.asarray(record["edge_index"], dtype=np.int64)
        edge_differences = (np.abs(features[source] - features[destination]).mean(axis=0)
                            if len(source) else np.zeros(features.shape[1], dtype=features.dtype))
        pooled.extend((features[record["source"]], features[record["destination"]],
                       route_features.mean(axis=0), route_features.max(axis=0), edge_differences,
                       np.asarray([len(features), len(source)], dtype=features.dtype)))
    return np.concatenate(pooled)


def _inference_latency(predict, inputs, synchronize=None):
    for row in inputs[:8]:
        predict(row)
    if synchronize:
        synchronize()
    elapsed = []
    for row in inputs:
        start = perf_counter_ns()
        predict(row)
        if synchronize:
            synchronize()
        elapsed.append((perf_counter_ns() - start) / 1_000_000)
    p50, p95 = np.percentile(elapsed, [50, 95])
    return {"records": len(elapsed), "p50_ms": float(p50), "p95_ms": float(p95),
            "scope": "warmed single-path prediction with model inputs prepared"}


def compare_models(records, out_dir="models/checkpoints", epochs=60, seed=42, hidden=64, lr=1e-3, *,
                   validation_records=None, order_seed=None, patience=12, min_epochs=1, min_delta=1e-8,
                   route_aware_rf=False, development_records=None, paths_per_update=1):
    if epochs < 1 or hidden < 1 or lr <= 0 or paths_per_update < 1:
        raise ValueError("epochs, hidden, learning rate and paths_per_update must be positive.")
    official_split = validation_records is not None
    if development_records is not None:
        if not official_split or not development_records or any(
            row.get("split") != "validation" for row in development_records
        ):
            raise ValueError("Expanded development scoring requires official validation records.")
        checkpoint_scenarios = {row["sample_id"].rsplit(":", 2)[0] for row in validation_records}
        development_scenarios = {row["sample_id"].rsplit(":", 2)[0] for row in development_records}
        if checkpoint_scenarios & development_scenarios:
            raise ValueError("Checkpoint and development scoring scenarios overlap.")
    if patience < 1 or not 1 <= min_epochs <= epochs or not np.isfinite(min_delta) or min_delta < 0:
        raise ValueError("Early stopping requires positive patience, 1 <= min_epochs <= epochs and finite nonnegative min_delta.")
    if route_aware_rf and not official_split:
        raise ValueError("Route-aware Random Forest requires GNNet records.")
    if official_split:
        if not records or not validation_records:
            raise ValueError("GNNet requires non-empty train and validation partitions.")
        if any(row.get("split") != "train" for row in records) or any(
            row.get("split") != "validation" for row in validation_records
        ):
            raise ValueError("GNNet pilot accepts only official train and validation records.")
        fit_size = len(records)
        checkpoint_end = fit_size + len(validation_records)
        records = [*records, *validation_records, *(development_records or ())]
        if len({(row["target_name"], row["target_unit"]) for row in records}) != 1:
            raise ValueError("GNNet train and validation targets must share a name and unit.")
    elif len(records) < 4:
        raise ValueError("Need at least four graph records for evaluation.")
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    groups = np.asarray([str(row.get("topology_id", "")).strip() for row in records])
    if np.any(groups == "") or (not official_split and len(np.unique(groups)) < 3):
        raise ValueError("Need at least three non-empty topology_id groups for disjoint fit, validation and test sets.")
    feature_dims = {np.asarray(row["x"]).shape[1] for row in records}
    if len(feature_dims) != 1:
        raise ValueError("All graphs must have the same number of node features.")

    # Split before preprocessing. No held-out topology contributes to scaler statistics.
    indices = np.arange(len(records))
    if official_split:
        fit_idx, val_idx = indices[:fit_size], indices[fit_size:checkpoint_end]
        test_idx = indices[:0]
        score_idx = val_idx if development_records is None else indices[checkpoint_end:]
        split_description = "official GNNet train and validation"
    else:
        train_val_idx, test_idx = next(
            GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed).split(indices, groups=groups)
        )
        if len(np.unique(groups[train_val_idx])) < 2:
            raise ValueError("Training partition needs at least two topology groups for validation.")
        fit_rel, val_rel = next(
            GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed + 1).split(
                train_val_idx, groups=groups[train_val_idx]
            )
        )
        fit_idx, val_idx = train_val_idx[fit_rel], train_val_idx[val_rel]
        if not len(fit_idx) or not len(val_idx) or not len(test_idx):
            raise ValueError("Topology split produced an empty partition; add more topology groups.")
        score_idx = test_idx
        split_description = "disjoint GroupShuffleSplit by topology_id"
    score_split = "expanded_development" if development_records is not None else "validation" if official_split else "test"

    fit_nodes = np.concatenate([np.asarray(records[int(i)]["x"], dtype=np.float32) for i in fit_idx], axis=0)
    feature_mean = fit_nodes.mean(axis=0)
    feature_std = fit_nodes.std(axis=0)
    feature_std[feature_std < 1e-8] = 1.0
    normalized = [
        {**row, "x": ((np.asarray(row["x"], dtype=np.float32) - feature_mean) / feature_std).astype(np.float32)}
        for row in records
    ]

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tensors = [_tensors(row, device) for row in normalized] if official_split else None

    def model_input(index):
        index = int(index)
        return _tensors(normalized[index], device) if tensors is None else tensors[index]

    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    reports = []
    target_name = records[0].get("target_name", "target")
    target_unit = records[0].get("target_unit", "unspecified")

    def partition_mse(model, partition):
        model.eval()
        losses = []
        with torch.no_grad():
            for index in partition:
                x, edge_index, target = model_input(index)
                losses.append(float((model(x, edge_index) - target).square().cpu()))
        return float(np.mean(losses))

    def score_breakdown(truth, predictions):
        error = np.asarray(predictions) - np.asarray(truth)
        breakdown = {"node_count": {}, "setting": {}, "scenario": {}}
        if official_split:
            breakdown.update({"path_hops": {}, "offered_load_band": {}})
            if development_records is not None:
                breakdown["development_slice"] = {}
            grouped = {key: {} for key in breakdown}
            for offset, index in enumerate(score_idx):
                row = records[int(index)]
                setting = row["sample_id"].split(":")[1].split("/")[0]
                grouped["node_count"].setdefault(str(len(row["x"])), []).append(offset)
                grouped["setting"].setdefault(setting, []).append(offset)
                grouped["scenario"].setdefault(row["sample_id"].rsplit(":", 2)[0], []).append(offset)
                if "route" in row:
                    grouped["path_hops"].setdefault(str(len(row["route"]) - 1), []).append(offset)
                if len(row["x"][0]) >= 18:
                    band = bisect_right(LOAD_BANDS, row["x"][0][16])
                    grouped["offered_load_band"].setdefault(str(band), []).append(offset)
                for label in row.get("development_slices", ()):
                    grouped["development_slice"].setdefault(label, []).append(offset)
            for dimension, values in grouped.items():
                for key, offsets in values.items():
                    residuals = error[offsets]
                    breakdown[dimension][key] = {
                        "records": len(offsets), "mae": float(np.mean(np.abs(residuals))),
                        "rmse": float(np.sqrt(np.mean(residuals ** 2))),
                        "p95_abs_error": float(np.percentile(np.abs(residuals), 95)),
                        "scenarios": len({records[int(score_idx[i])]["sample_id"].rsplit(":", 2)[0] for i in offsets}),
                    }
        return breakdown

    def validation_details(truth, predictions):
        absolute = np.abs(np.asarray(predictions) - np.asarray(truth))
        groups = score_breakdown(truth, predictions)
        worst = {}
        for dimension, slices in groups.items():
            supported = {key: value for key, value in slices.items()
                         if dimension == "scenario" or value["scenarios"] >= 3}
            if supported:
                key = max(supported, key=lambda name: supported[name]["mae"])
                worst[dimension] = {"group": key, **supported[key]}
        return {"validation_breakdown": groups, "worst_validation_groups": worst,
                "p95_abs_error": float(np.percentile(absolute, 95)), "max_abs_error": float(absolute.max())}

    for name in MODEL_REGISTRY:
        torch.manual_seed(seed)
        order_rng = np.random.default_rng(seed if order_seed is None else order_seed)
        model = build_model(name, next(iter(feature_dims)), hidden).to(device)
        if order_seed is not None:
            torch.manual_seed(order_seed)
        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
        initial_training_mse = partition_mse(model, fit_idx)
        initial_validation_mse = partition_mse(model, val_idx)
        history = []
        best_loss, best_state, stale, best_epoch = float("inf"), None, 0, 0
        for epoch in range(epochs):
            model.train()
            order = fit_idx.copy()
            order_rng.shuffle(order)
            training_losses = []
            for position, index in enumerate(order):
                x, edge_index, target = model_input(index)
                if position % paths_per_update == 0:
                    optimizer.zero_grad(set_to_none=True)
                    window_size = min(paths_per_update, len(order) - position)
                loss = (model(x, edge_index) - target).square()
                training_losses.append(float(loss.detach().cpu()))
                (loss / window_size if window_size > 1 else loss).backward()
                if (position + 1) % paths_per_update == 0 or position + 1 == len(order):
                    torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                    optimizer.step()
            validation_loss = partition_mse(model, val_idx)
            history.append({"epoch": epoch + 1, "online_training_mse": float(np.mean(training_losses)),
                            "validation_mse": validation_loss,
                            "optimizer_updates": (len(order) + paths_per_update - 1) // paths_per_update})
            if validation_loss < best_loss - min_delta:
                best_loss = validation_loss
                best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
                best_epoch = epoch + 1
                stale = 0
            else:
                stale += 1
            if epoch + 1 >= min_epochs and stale >= patience:
                break
        if best_state is None:
            raise RuntimeError(f"{name} did not produce a validation checkpoint.")
        model.load_state_dict(best_state)
        model.eval()
        truth, predictions = [], []
        with torch.no_grad():
            for index in score_idx:
                x, edge_index, target = model_input(index)
                truth.append(float(target.cpu()))
                predictions.append(float(model(x, edge_index).cpu()))
        report = {
            "model": name, "target": target_name, "target_unit": target_unit,
            "records": len(records), "fit_records": len(fit_idx),
            "validation_records": len(val_idx), "test_records": len(test_idx),
            "score_records": len(score_idx),
            "fit_topology_groups": len(set(groups[fit_idx])),
            "validation_topology_groups": len(set(groups[val_idx])),
            "test_topology_groups": len(set(groups[test_idx])),
            "epochs_run": epoch + 1, "validation_mse": best_loss,
            "initial_training_mse": initial_training_mse,
            "initial_validation_mse": initial_validation_mse,
            "checkpoint_training_mse": partition_mse(model, fit_idx),
            "loss_history": history,
            "best_epoch": best_epoch,
            "mae": float(mean_absolute_error(truth, predictions)),
            "rmse": float(np.sqrt(mean_squared_error(truth, predictions))),
            "r2": float(r2_score(truth, predictions)) if len(truth) > 1 else None,
            "device": str(device), "split": split_description, "score_split": score_split, "seed": seed,
            "warning": "Scores apply only to this target, unit, data provenance and split. Repeat across held-out topologies before making generalisation claims.",
        }
        if official_split:
            report.update(validation_details(truth, predictions))
            with torch.inference_mode():
                report["inference"] = _inference_latency(
                    lambda row: model(row[0], row[1]), [model_input(i) for i in score_idx],
                    torch.cuda.synchronize if device.type == "cuda" else None,
                )
        torch.save({
            "model_name": name, "state_dict": model.state_dict(),
            "input_dim": next(iter(feature_dims)), "hidden": hidden,
            "feature_mean": feature_mean.tolist(), "feature_std": feature_std.tolist(),
            "evaluation": report,
        }, output / f"{name.lower()}_best.pt")
        (output / f"{name.lower()}_metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        reports.append(report)

    # Both baselines use the GNN fit and scoring partitions.
    y_fit = np.asarray([normalized[int(i)]["target"] for i in fit_idx], dtype=float)
    y_test = np.asarray([normalized[int(i)]["target"] for i in score_idx], dtype=float)
    common = {
        "target": target_name, "target_unit": target_unit, "records": len(records),
        "fit_records": len(fit_idx), "validation_records": len(val_idx), "test_records": len(test_idx),
        "score_records": len(score_idx),
        "fit_topology_groups": len(set(groups[fit_idx])),
        "validation_topology_groups": len(set(groups[val_idx])),
        "test_topology_groups": len(set(groups[test_idx])),
        "split": split_description if official_split else "Same topology-held-out fit/test partitions as GNN models",
        "score_split": score_split, "seed": seed,
    }
    mean_prediction = np.full_like(y_test, y_fit.mean())
    mean_report = {
        **common, "model": "MeanRegressor",
        "mae": float(mean_absolute_error(y_test, mean_prediction)),
        "rmse": float(np.sqrt(mean_squared_error(y_test, mean_prediction))),
        "r2": float(r2_score(y_test, mean_prediction)) if len(y_test) > 1 else None,
    }
    if official_split:
        mean_report.update(validation_details(y_test, mean_prediction))
        constant = float(mean_prediction[0])
        mean_report["inference"] = _inference_latency(lambda _: constant, y_test)
    reports.append(mean_report)

    rf_fit = np.stack([_pooled_features(normalized[int(i)], route_aware_rf) for i in fit_idx])
    rf_test = np.stack([_pooled_features(normalized[int(i)], route_aware_rf) for i in score_idx])
    forest = RandomForestRegressor(n_estimators=300, min_samples_leaf=2,
                                   random_state=seed if order_seed is None else order_seed,
                                   n_jobs=1 if official_split else -1)
    forest.fit(rf_fit, y_fit)
    rf_predictions = forest.predict(rf_test)
    rf_report = {
        **common, "model": "RandomForestRegressor",
        "mae": float(mean_absolute_error(y_test, rf_predictions)),
        "rmse": float(np.sqrt(mean_squared_error(y_test, rf_predictions))),
        "r2": float(r2_score(y_test, rf_predictions)) if len(y_test) > 1 else None,
        "features": ("global and route mean/max, endpoint vectors, adjacency endpoint differences and graph counts"
                     if route_aware_rf else "mean/max pooled node features") + "; train-only scaler",
        "feature_count": int(rf_fit.shape[1]),
    }
    if official_split:
        rf_report.update(validation_details(y_test, rf_predictions))
        rf_report["inference"] = _inference_latency(lambda row: forest.predict(row[None, :]), rf_test)
    if route_aware_rf:
        reference = RandomForestRegressor(n_estimators=300, min_samples_leaf=2,
                                          random_state=forest.random_state, n_jobs=1)
        reference.fit(np.stack([_pooled_features(normalized[int(i)]) for i in fit_idx]), y_fit)
        reference_scores = reference.predict(np.stack([_pooled_features(normalized[int(i)]) for i in score_idx]))
        rf_report["pooled_only_reference"] = {
            "feature_count": 2 * next(iter(feature_dims)),
            "mae": float(mean_absolute_error(y_test, reference_scores)),
            "rmse": float(np.sqrt(mean_squared_error(y_test, reference_scores))),
        }
    joblib.dump({
        "model": forest, "feature_mean": feature_mean.tolist(),
        "feature_std": feature_std.tolist(), "evaluation": rf_report,
    }, output / "randomforest_baseline.joblib")
    (output / "randomforest_baseline_metrics.json").write_text(json.dumps(rf_report, indent=2), encoding="utf-8")
    reports.append(rf_report)

    comparison = {
        "models": reports,
        "selection_rule": (
            "Compare on GNNet validation only. Reserve labelled test for final evaluation."
            if official_split else
            "Compare all GNNs with MeanRegressor and RandomForestRegressor on identical held-out topology groups; select using held-out MAE/RMSE and calibration."
        ),
        "data_count": len(records), "target": target_name, "target_unit": target_unit, "split_seed": seed,
        "protocol": {"initialization_seed": seed, "order_and_dropout_seed": order_seed, "max_epochs": epochs,
                     "min_epochs": min_epochs, "patience": patience, "min_delta": min_delta,
                     "checkpoint_metric": "validation_mse", "hidden": hidden, "learning_rate": lr,
                     "route_aware_rf": route_aware_rf, "paths_per_update": paths_per_update},
    }
    (output / "model_comparison.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")
    if development_records is not None:
        return sorted(reports, key=lambda row: row["validation_breakdown"]["development_slice"]["core"]["mae"])
    return sorted(reports, key=lambda row: row["mae"])
