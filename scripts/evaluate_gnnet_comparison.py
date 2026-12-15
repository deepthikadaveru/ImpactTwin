"""Score selected four-model snapshots on disjoint GNNet cohorts after fitting."""
import argparse
from collections import defaultdict
import gzip
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import subprocess
import sys

import numpy as np
import torch

from impacttwin.gnn.campaign import TARGETS, make_batch
from impacttwin.gnn.campaign_quality import build_candidate, decode, score, standardized
from impacttwin.gnn.execution import move_tree, resolve_device, runtime_identity
from impacttwin.gnn.gnnet_audit import iter_archive, training_inventory
from impacttwin.gnn.scenario_schedule import rotating_path_ranks
from resume_gnnet_quality_campaign import wait_for_windows_process
from run_gnnet_quality_campaign import (
    campaign_lock, load_development, load_evaluation, publish_atomic, read_comparison_plan,
)


def reference(data):
    batches, groups, scenarios = data
    return batches, groups, scenarios, torch.cat([b[2] for b in batches]), torch.cat([b[3] for b in batches])


def predict(model, normalization, batches):
    device = next(model.parameters()).device
    normalization = move_tree(normalization, device) if device.type == "cuda" else normalization
    with torch.inference_mode():
        return torch.cat([decode(model(standardized(x.to(device), normalization), edges.to(device)), normalization).cpu()
                          for x, edges, _, _ in batches])


def intervals(cal_prediction, cal, eval_prediction, evaluation):
    _, cal_groups, _, cal_y, cal_valid = cal
    _, groups, _, y, valid = evaluation
    cal_errors = (cal_prediction - cal_y).abs().numpy()
    eval_errors = (eval_prediction - y).abs().numpy()
    result = {}
    for i, target in enumerate(TARGETS):
        maxima = sorted(float(cal_errors[mask & cal_valid[:, i].numpy(), i].max())
                        for key, mask in cal_groups.items() if key.startswith("archive:")
                        and (mask & cal_valid[:, i].numpy()).any())
        rank = ceil((len(maxima) + 1) * .9)
        if rank > len(maxima):
            result[target] = {"status": "insufficient_calibration_archives", "calibration_archives": len(maxima)}
            continue
        radius = maxima[rank - 1]
        good = eval_errors[:, i] <= radius
        covered = {}
        for key, mask in groups.items():
            observed = mask & valid[:, i].numpy()
            if observed.any():
                covered[key] = {"paths": int(observed.sum()), "inside": int(good[observed].sum())}
        result[target] = {"calibration_archives": len(maxima), "nominal": .9, "radius": radius,
                          "evaluation_archives": sum(key.startswith("archive:") for key in covered),
                          "covered_archives": sum(key.startswith("archive:") and row["inside"] == row["paths"]
                                                  for key, row in covered.items()),
                          "groups": {key: row for key, row in covered.items() if not key.startswith("archive:")}}
    return result


def paired_traffic(data, archives, seed):
    """Match one disjoint pair per reserved archive on exact topology and routing."""
    root, _ = training_inventory(data)
    for archive in archives:
        rows = [(meta, row) for meta, row in iter_archive(
            root / archive, root, {2, 8, 14, 20}, training_inputs=True,
        ) if meta.get("eligible") and row["override_path"] is None]
        for i, (left_meta, left) in enumerate(rows):
            for right_meta, right in rows[i + 1:]:
                if (left["graph_path"], left["route_path"]) != (right["graph_path"], right["route_path"]):
                    continue
                if np.array_equal(left["traffic_rows"], right["traffic_rows"]):
                    continue
                lookup_a, lookup_b = [{int(path): k for k, path in enumerate(row["index"])} for row in (left, right)]
                paths = sorted(lookup_a.keys() & lookup_b.keys())
                if not paths:
                    continue
                ranks = rotating_path_ranks(left_meta["id"], len(paths), 24, 0, seed)
                yield archive, left_meta["id"], right_meta["id"], (
                    make_batch(left_meta, left, [lookup_a[paths[r]] for r in ranks]),
                    make_batch(right_meta, right, [lookup_b[paths[r]] for r in ranks]),
                )
                break
            else:
                continue
            break


def score_deltas(model, norm, paired):
    report = {}
    for archive, baseline, proposal, (left, right) in paired:
        prediction = predict(model, norm, [right]) - predict(model, norm, [left])
        truth = right[2] - left[2]
        valid = right[3] & left[3]
        rows = {}
        for col, target in enumerate(TARGETS):
            actual = truth[valid[:, col], col]
            predicted = prediction[valid[:, col], col]
            changed = actual != 0
            if len(actual):
                rows[target] = {"n": len(actual), "delta_mae": float((predicted - actual).abs().mean()),
                                "nonzero_actual": int(changed.sum()),
                                "direction_matches": int((actual[changed].sign() == predicted[changed].sign()).sum())}
        report[archive] = {"baseline": baseline, "proposal": proposal, "targets": rows}
    return report


def select_checkpoint(summary, name, shared):
    return min(((i, row["candidates"][name]["best"]) for i, row in enumerate(summary["history"][:shared])),
               key=lambda pair: (not pair[1]["passed"], pair[1]["objective"]))


def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def require_freeze(path, protocol, runs, summaries, shared, scope):
    """Verify an explicitly approved selection against immutable summaries and snapshots."""
    if path is None:
        raise ValueError("An approved evaluation freeze record is required before opening reserved labels")
    freeze = json.loads(path.read_text(encoding="utf-8"))
    if (freeze.get("schema") != 1 or freeze.get("decision") != "freeze_selection"
            or freeze.get("scope") != scope or freeze.get("protocol_sha256") != protocol
            or freeze.get("shared_completed_tiers") != shared or not freeze.get("training_decision")):
        raise ValueError("The freeze record does not authorize this evaluation")
    for run, summary in zip(runs, summaries, strict=True):
        approved = freeze.get("seeds", {}).get(run.name, {})
        if (approved.get("summary_sha256") != file_sha(run / "summary.json")
                or approved.get("progress_sha256") != file_sha(run / "progress.pt")):
            raise ValueError(f"The durable campaign state changed after approval: {run.name}")
        for name in summary["config"]["candidates"]:
            stage, best = select_checkpoint(summary, name, shared)
            expected = {"stage": stage, "epoch": best["epoch"], "sha256": file_sha(run / f"stage-{stage}-{name}.pt")}
            if approved.get("checkpoints", {}).get(name) != expected:
                raise ValueError(f"Checkpoint selection differs from the approved record: {run.name}/{name}")
    return freeze


def official_test(args, freeze, plan_hash, runs, device):
    independent_path = args.run / "independent-development.json"
    if (freeze.get("independent_report_sha256") != file_sha(independent_path)
            or freeze.get("test_manifest_sha256") != file_sha(args.test_manifest)):
        raise ValueError("The independent report and labelled-test manifest must match the approved hashes")
    independent = json.loads(independent_path.read_text(encoding="utf-8"))
    if independent["protocol_sha256"] != plan_hash:
        raise ValueError("Independent evidence belongs to another protocol")
    with gzip.open(args.test_manifest, "rt", encoding="utf-8") as handle:
        manifest = json.load(handle)
    if manifest["split"] != "test-with-labels" or "core" not in manifest["groups"] or not manifest["records"]:
        raise ValueError("A nonempty, frozen labelled-test cohort is required")
    choices = freeze.get("targets", {})
    available_runs = {run.name: run for run in runs}
    if set(choices) != set(TARGETS) or any(
            choice["seed"] not in available_runs or choice["architecture"] not in freeze["seeds"][choice["seed"]]["checkpoints"]
            for choice in choices.values()):
        raise ValueError("Freeze one approved seed and architecture per target")
    if args.verify_only:
        print("Official test authorization and manifest verified. No archives opened.")
        return
    path = args.run / "official-labelled-test.json"
    if path.exists():
        raise ValueError("Official labelled-test receipt already exists")
    by_archive = defaultdict(lambda: defaultdict(list))
    for tag, records in manifest["groups"].items():
        for identity, index in records:
            archive = identity.rsplit(":", 2)[0]
            by_archive[archive][tag].append((identity, index))
    target_models = {}
    for col, target in enumerate(TARGETS):
        seed, name = choices[target]["seed"], choices[target]["architecture"]
        selected = freeze["seeds"][seed]["checkpoints"][name]
        artifact = torch.load(available_runs[seed] / f"stage-{selected['stage']}-{name}.pt",
                              map_location="cpu", weights_only=True)
        norm = artifact["calibration"]
        model = build_candidate(name, artifact["config"]["hidden"], norm)
        model.load_state_dict(artifact["model"], strict=True)
        target_models[target] = model.to(device).eval(), norm, selected | choices[target]
    y_parts, valid_parts, estimate_parts, group_parts = [], [], [], []
    scenarios = 0
    for archive, tags in sorted(by_archive.items()):
        subset = {"split": "test-with-labels", "groups": tags,
                  "records": len({row for rows in tags.values() for row in rows})}
        batches, groups, count, y, valid = reference(load_evaluation(args.data, subset, "test-with-labels",
            [archive], allow_labelled_test=True, intensity_groups=True))
        y_parts.append(y)
        valid_parts.append(valid)
        group_parts.append(groups)
        estimate_parts.append(torch.column_stack([predict(model, norm, batches)[:, col]
            for col, (model, norm, _) in enumerate(target_models.values())]))
        scenarios += count
    y, valid, estimates = map(torch.cat, (y_parts, valid_parts, estimate_parts))
    if len(y) != manifest["records"]:
        raise ValueError("Labelled-test record count differs from the approved manifest")
    groups = {tag: np.concatenate([part.get(tag, np.zeros(len(batch), dtype=bool))
                                   for part, batch in zip(group_parts, y_parts, strict=True)])
              for tag in set().union(*group_parts)}
    result = {"protocol_sha256": plan_hash, "freeze_sha256": file_sha(args.freeze), "scenarios": scenarios,
              "paths": len(y), "execution": runtime_identity(device), "targets": {}}
    for col, target in enumerate(TARGETS):
        mask = torch.zeros_like(valid)
        mask[:, col] = valid[:, col]
        scored = score(estimates, y, mask, groups, detailed=True)
        result["targets"][target] = target_models[target][2] | {"scores": {key: row[target]
            for key, row in scored.items() if target in row}}
    temporary = path.with_suffix(".pending")
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    publish_atomic(temporary, path)


DEFAULT_STRESS_MANIFEST = Path("docs/experiments/gnnet-constrained/development.json.gz")


def verify_stress_manifest(freeze, path):
    if freeze.get("stress_manifest_sha256") != file_sha(path):
        raise ValueError("The official validation stress manifest must match the approved freeze.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--stress-manifest", type=Path,
                        default=DEFAULT_STRESS_MANIFEST)
    parser.add_argument("--wait-supervisor", type=int, help="Wait for an already launched Windows supervisor")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--skip-demo", action="store_true")
    parser.add_argument("--freeze", type=Path, help="Explicitly approved campaign and checkpoint freeze record")
    parser.add_argument("--test-manifest", type=Path, help="Run the separately approved official labelled-test cohort")
    parser.add_argument("--verify-only", action="store_true", help="Check approval and file identities without opening archives")
    args = parser.parse_args()
    if args.wait_supervisor is not None:
        wait_for_windows_process(args.wait_supervisor)
        status = [json.loads(line) for line in (args.run / "supervisor.log").read_text().splitlines()
                  if line.startswith('{"stop":')]
        if not status or status[-1]["stop"] not in ("quality_gate", "tier_budget_complete"):
            print("Evaluation deferred until the comparison finishes a quality or tier gate.")
            return
    torch.set_num_threads(1)
    device = resolve_device(args.device)
    plan = read_comparison_plan(args.plan)
    with campaign_lock(args.run / "supervisor.lock"):
        report_path = args.run / "independent-development.json"
        if report_path.exists() and not (args.test_manifest or args.verify_only):
            raise ValueError("Independent development receipt already exists")
        runs = [args.run / f"seed-{seed}" for seed in plan["initialization_seeds"]]
        summaries = [json.loads((run / "summary.json").read_text()) for run in runs]
        shared = min(len(summary["history"]) for summary in summaries)
        if not shared:
            raise ValueError("Both seeds must complete a matched tier before evaluation")
        digest = sha256(args.plan.read_bytes()).hexdigest()
        if any(summary["config"].get("comparison_plan") != digest for summary in summaries):
            raise ValueError("Run summaries belong to a different protocol")
        freeze = require_freeze(args.freeze, digest, runs, summaries, shared,
                                "official_labelled_test" if args.test_manifest else "independent_development")
        if args.test_manifest:
            official_test(args, freeze, digest, runs, device)
            return
        verify_stress_manifest(freeze, args.stress_manifest)
        if args.verify_only:
            print("Independent development authorization verified. No archives opened.")
            return
        cal, eval_data = [reference(load_evaluation(args.data, plan["groups"][role], "train", plan["archives"][role]))
                          for role in ("calibration", "evaluation")]
        stress = reference(load_development(args.data, args.stress_manifest))
        paired = list(paired_traffic(args.data, plan["archives"]["evaluation"], plan["sampling_seed"]))
        result = {"protocol_sha256": digest, "shared_completed_tiers": shared, "runs": {},
                  "execution": runtime_identity(device)}
        for run, summary in zip(runs, summaries, strict=True):
            models = {}
            for name in summary["config"]["candidates"]:
                stage, best = select_checkpoint(summary, name, shared)
                path = run / f"stage-{stage}-{name}.pt"
                checkpoint = torch.load(path, map_location="cpu", weights_only=True)
                if checkpoint["config"]["comparison_plan"] != digest or checkpoint["name"] != name:
                    raise ValueError(f"Unmatched checkpoint: {path}")
                norm = checkpoint["calibration"]
                model = build_candidate(name, checkpoint["config"]["hidden"], norm)
                model.load_state_dict(checkpoint["model"])
                model.to(device).eval()
                estimates = predict(model, norm, eval_data[0])
                scores = score(estimates, eval_data[3], eval_data[4], eval_data[1], detailed=True)
                stress_scores = score(predict(model, norm, stress[0]), stress[3], stress[4], stress[1], detailed=True)
                models[name] = {"checkpoint": str(path), "sha256": sha256(path.read_bytes()).hexdigest(),
                                "stage": stage, "epoch": best["epoch"], "in_domain": scores, "official_stress": stress_scores,
                                "intervals": intervals(predict(model, norm, cal[0]), cal, estimates, eval_data),
                                "paired_traffic_deltas": score_deltas(model, norm, paired)}
            result["runs"][run.name] = models
        temporary = report_path.with_suffix(".pending")
        temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        publish_atomic(temporary, report_path)
    print(report_path)
    demo = args.run / "complete-network-demo.json"
    if not args.skip_demo and not demo.exists():
        subprocess.run([sys.executable, str(Path(__file__).with_name("predict_gnnet_scenario.py")),
                        "--plan", str(args.plan), "--seed-run", str(runs[0]), "--stage", str(shared - 1),
                        "--data", str(args.data), "--out", str(demo), "--suggest-capacity-change"], check=True)


if __name__ == "__main__":
    main()
