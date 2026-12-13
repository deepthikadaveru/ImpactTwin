"""Replay the frozen checkpoint-selection cohort without opening reserved outcomes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter

import numpy as np
import torch

from evaluate_gnnet_comparison import predict, reference, select_checkpoint
from impacttwin.gnn.campaign import TARGETS, make_batch
from impacttwin.gnn.campaign_quality import assess, build_candidate, score
from impacttwin.gnn.gnnet_audit import _archive_members, iter_archive, training_inventory
from impacttwin.gnn.scenario_schedule import rotating_path_ranks
from prepare_gnnet_kaggle import NAMES, PLAN, digest, verify, write_json
from run_gnnet_quality_campaign import (
    IN_DOMAIN_STRESS, LIMITS, host_available_bytes, load_evaluation, load_reference, peak_working_set,
    read_comparison_plan, train_baselines, visit_archive,
)
from supervise_gnnet_comparison import promotable


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fit_archives(root, inventory, plan):
    reserved = set().union(*plan["archives"].values())
    archives = {}
    for path in inventory:
        relative = path.relative_to(root).as_posix()
        if relative in reserved:
            continue
        rank = sha256(f"{plan['sampling_seed']}:{relative}".encode()).digest()
        size = path.parent.name
        if size not in archives or rank < archives[size][0]:
            archives[size] = (rank, path)
    return [path for _, path in archives.values()]


def intervention(left, right):
    if (left["graph_path"], left["route_path"]) != (right["graph_path"], right["route_path"]):
        return None
    capacity_changed = not np.array_equal(left["capacity"], right["capacity"])
    traffic_changed = not np.array_equal(left["traffic_rows"], right["traffic_rows"])
    if traffic_changed and not capacity_changed:
        return "traffic_matrix"
    if capacity_changed and left["traffic_config"] == right["traffic_config"]:
        return "link_capacity"
    return None


def development_pairs(root, plan):
    for archive in plan["archives"]["selection"]:
        source = root / archive
        configs = _archive_members(source, ("traffic.txt",))["traffic.txt"]
        rows = []
        for meta, data in iter_archive(source, root, training_inputs=True):
            if meta.get("eligible"):
                data["traffic_config"] = configs[int(meta["id"].rsplit(":", 2)[1])]
                rows.append((meta, data))
        issued = set()
        for i, (first, left) in enumerate(rows):
            for second, right in rows[i + 1:]:
                kind = intervention(left, right)
                if not kind or kind in issued:
                    continue
                a, b = [{int(index): j for j, index in enumerate(row["index"])} for row in (left, right)]
                common = sorted(a.keys() & b.keys())
                if not common:
                    continue
                ranks = rotating_path_ranks(first["id"], len(common), 24, 0, plan["sampling_seed"])
                issued.add(kind)
                yield (kind, archive, first["id"], second["id"],
                       make_batch(first, left, [a[common[k]] for k in ranks]),
                       make_batch(second, right, [b[common[k]] for k in ranks]))


def largest_changed(magnitude, count):
    """Include ties at the k-th nonzero magnitude and keep zero claims empty."""
    nonzero = magnitude[magnitude > 0]
    if not count or not len(nonzero):
        return np.zeros(len(magnitude), dtype=bool)
    threshold = np.sort(nonzero)[-min(len(nonzero), count)]
    return magnitude >= threshold


def delta_metrics(actual, predicted, clusters):
    difference = predicted - actual
    changed = actual != 0
    matches = np.sign(actual[changed]) == np.sign(predicted[changed])
    tp = fp = fn = 0
    for archive in np.unique(clusters):
        keep = clusters == archive
        count = (int(keep.sum()) + 3) // 4
        affected = largest_changed(np.abs(actual[keep]), count)
        flagged = largest_changed(np.abs(predicted[keep]), count)
        tp += int((affected & flagged).sum())
        fp += int((~affected & flagged).sum())
        fn += int((affected & ~flagged).sum())
    return {
        "paths": len(actual), "archives": len(np.unique(clusters)),
        "delta_mae": float(np.abs(difference).mean()), "delta_bias": float(difference.mean()),
        "magnitude_mae": float(np.abs(np.abs(predicted) - np.abs(actual)).mean()),
        "no_change_mae": float(np.abs(actual).mean()),
        "actual_nonzero": int(changed.sum()),
        "direction_agreement": float(matches.mean()) if len(matches) else None,
        "affected_precision": tp / (tp + fp) if tp + fp else None,
        "affected_recall": tp / (tp + fn) if tp + fn else None,
        "affected_f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    }


def paired_metrics(model, normalization, pairs):
    results = {}
    for kind in sorted({pair[0] for pair in pairs}):
        rows = [row for row in pairs if row[0] == kind]
        left, right = [[row[index] for row in rows] for index in (4, 5)]
        observed = torch.cat([b[2] - a[2] for a, b in zip(left, right, strict=True)]).numpy()
        valid = torch.cat([b[3] & a[3] for a, b in zip(left, right, strict=True)]).numpy()
        predicted = (predict(model, normalization, right) - predict(model, normalization, left)).numpy()
        clusters = np.repeat([row[1] for row in rows], [len(batch[2]) for batch in left])
        results[kind] = {target: delta_metrics(observed[valid[:, col], col], predicted[valid[:, col], col],
                                              clusters[valid[:, col]])
                         for col, target in enumerate(TARGETS) if valid[:, col].any()}
    return results


def load_snapshot(path, summary, name, plan_hash, files):
    identity = files[f"{path.parent.name}/{path.name}"]
    if digest(path) != identity:
        raise ValueError(f"Restored snapshot hash differs: {path.name}")
    artifact = torch.load(path, map_location="cpu", weights_only=True)
    if artifact["name"] != name or artifact["config"] != summary["config"] or artifact["config"]["comparison_plan"] != plan_hash:
        raise ValueError(f"Checkpoint identity mismatch: {path}")
    norm = artifact["calibration"]
    model = build_candidate(name, artifact["config"]["hidden"], norm)
    model.load_state_dict(artifact["model"], strict=True)
    return model.eval(), norm, identity


def rank_targets(runs):
    ranking = {}
    for target in TARGETS:
        rows = []
        for name in NAMES:
            models = [run["selection"][name] for run in runs.values()]
            errors = [model["scores"]["core"][target]["mae"] for model in models]
            rows.append({"architecture": name, "mae_mean": mean(errors), "mae_sample_sd": stdev(errors),
                         "passes_both_seed_target_gates": all(all(model["checks"][target].values()) for model in models)})
        ranking[target] = sorted(rows, key=lambda row: row["mae_mean"])
    return ranking


def run(source, restored, data, out):
    started = perf_counter()
    torch.set_num_threads(2)
    plan, plan_hash = read_comparison_plan(PLAN), digest(PLAN)
    receipt = read_json(restored / "source-transfer-receipt.json")
    if receipt != read_json(source / "transfer-receipt.json") or receipt["protocol_sha256"] != plan_hash:
        raise ValueError("Restore the verified original export first")
    files = {row["path"]: row["sha256"] for row in receipt["files"]}
    verify(source, [row for row in receipt["files"] if row["path"] == "gnnet-data-manifest.json"])
    seeds = [f"seed-{seed}" for seed in plan["initialization_seeds"]]
    for seed in seeds:
        rows = [row for row in receipt["files"] if row["path"] in (f"{seed}/summary.json", f"{seed}/progress.pt")]
        verify(restored, rows)
        state = torch.load(restored / seed / "progress.pt", map_location="cpu", weights_only=True)
        if any(set(state["visits"]) & set(group) for group in plan["archives"].values()):
            raise ValueError("Fitting ledger overlaps a reserved archive")
    summaries = [read_json(restored / seed / "summary.json") for seed in seeds]
    shared = min(len(summary["history"]) for summary in summaries)
    if not shared or any(summary["config"]["comparison_plan"] != plan_hash for summary in summaries):
        raise ValueError("Need matched checkpoint history from the frozen plan")
    for tier in range(shared):
        budgets = [[row["updates"] for row in arm["curve"]] for summary in summaries
                   for arm in summary["history"][tier]["candidates"].values()]
        if not all(budget == budgets[0] for budget in budgets):
            raise ValueError(f"Unmatched optimization budget in tier {tier + 1}")
    root, inventory = training_inventory(data)
    fitted = fit_archives(root, inventory, plan)
    wanted = set(plan["archives"]["selection"]) | {p.relative_to(root).as_posix() for p in fitted}
    prefix = root.relative_to(data).as_posix() + "/"
    entries = [entry for entry in read_json(source / "gnnet-data-manifest.json")["files"]
               if entry["path"].startswith(prefix) and entry["path"][len(prefix):] in wanted]
    if len(entries) != len(wanted):
        raise ValueError("Missing official archive checksum")
    verify(data, entries)
    batches, groups, scenarios, labels, valid = reference(load_evaluation(
        data, plan["groups"]["selection"], "train", plan["archives"]["selection"], intensity_groups=True))
    preparation = perf_counter() - started
    print(f"Verified {len(entries)} archive hashes. Selection: {len(labels)} paths, {scenarios} scenarios.", flush=True)
    pairs = list(development_pairs(root, plan))
    result = {"status": "development_only", "protocol_sha256": plan_hash, "matched_completed_tiers": shared,
              "paths": len(labels), "scenarios": scenarios, "selection_archives": len(plan["archives"]["selection"]),
              "selection_preparation_seconds": preparation, "archive_hashes_verified": len(entries),
              "tiers": [{"tier": i + 1, "archive_quota_per_size": plan["quotas"][i],
                         "advance": promotable(summaries, i)} for i in range(shared)],
              "pair_identities": [row[:4] for row in pairs], "runs": {}}
    plot_values = {}
    for seed, summary in zip(seeds, summaries, strict=True):
        run_result = {"selection": {}, "history": {}, "exposure": {
            key: summary[key] for key in ("stage", "epoch", "cursor", "unique_paths", "unique_scenarios", "path_exposures")}}
        for name in NAMES:
            chosen, _ = select_checkpoint(summary, name, shared)
            history = []
            for stage, tier in enumerate(summary["history"]):
                available = host_available_bytes()
                if available is not None and available < 1536 * 2**20:
                    raise RuntimeError("Evaluation paused before inference at the 1.5 GiB host-memory floor")
                path = restored / seed / f"stage-{stage}-{name}.pt"
                model, norm, checkpoint_hash = load_snapshot(path, summary, name, plan_hash, files)
                start = perf_counter()
                estimated = predict(model, norm, batches)
                inference = perf_counter() - start
                scores = score(estimated, labels, valid, groups, detailed=True)
                best = tier["candidates"][name]["best"]
                _, checks = assess(scores, summary["baselines"]["mean"], summary["baselines"]["median"],
                                   (0, 1, 2), IN_DOMAIN_STRESS)
                drift = {target: scores["core"][target]["mae"] - best["scores"]["core"][target]["mae"] for target in TARGETS}
                row = {"tier": stage + 1, "epoch": best["epoch"], "updates": best["updates"],
                       "checkpoint_sha256": checkpoint_hash, "core": scores["core"], "mae_replay_difference": drift,
                       "checks_match_saved": checks == best["checks"],
                       "curve": [{"epoch": row["epoch"], "train_loss": row["training_loss"],
                                  "mae": {t: m["mae"] for t, m in row["scores"]["core"].items()}}
                                 for row in tier["candidates"][name]["curve"]]}
                history.append(row)
                if stage == chosen:
                    run_result["selection"][name] = row | {"scores": scores, "checks": checks,
                         "inference_ms": inference * 1000, "inference_microseconds_per_path": inference * 1e6 / len(labels),
                         "paired": paired_metrics(model, norm, pairs)}
                    plot_values[(seed, name)] = estimated.numpy()
            run_result["history"][name] = history
        result["runs"][seed] = run_result
        print(f"Completed {seed}: {len(summary['history']) * len(NAMES)} snapshots.", flush=True)
    fit = [batch for archive in fitted for _, batch in visit_archive(
        archive, root, 0, plan["profile"]["choice"]["paths_per_scenario"], plan["sampling_seed"])]
    norm = torch.load(restored / seeds[0] / f"stage-0-{NAMES[0]}.pt", map_location="cpu", weights_only=True)["calibration"]
    result["baselines"] = train_baselines(fit, batches, norm, labels, valid, groups, plan["sampling_seed"], detailed=True)
    load = load_reference(fit, batches, labels, valid, groups)
    result["load_loss_baseline"] = {key: load[key] for key in ("groups", "positive", "zero", "support_flags")}
    result["baseline_fit_paths"] = sum(len(batch[2]) for batch in fit)
    result["ranking"] = rank_targets(result["runs"])
    result["peak_working_set_bytes"] = peak_working_set()
    result["wall_seconds"] = perf_counter() - started
    write_json(out / "selection-evaluation.json", result)
    np.savez_compressed(out / "plot-values.npz", labels=labels.numpy(), valid=valid.numpy(),
                        **{f"{seed}:{name}": values for (seed, name), values in plot_values.items()})
    print(out / "selection-evaluation.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "restored", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--data", type=Path, default=Path("data"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    run(args.source, args.restored, args.data, args.out)


if __name__ == "__main__":
    main()
