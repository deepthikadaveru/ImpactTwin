"""Resume only the approved seed through the durable GNNet Tier 5 boundary."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import disk_usage
import subprocess

import torch

from impacttwin.gnn.execution import resolve_device, runtime_identity
from kaggle_gnnet import worker_command
from prepare_gnnet_kaggle import NAMES, PLAN, digest, inspect_run, make_bundle, restore, verify, write_json
from run_gnnet_quality_campaign import campaign_lock, host_available_bytes, read_comparison_plan
from supervise_gnnet_comparison import promotable


PEER = "seed-20261212"
TARGET = "seed-20261214"
STAGE = 4
LIMIT = STAGE + 1
MAX_SECONDS = 21_600
APPROVED_RECEIPT = "5b81f327cc271237b84762417d5a7de93dd39740b61ebd0ca35814779b1f53d8"
APPROVED_CURSOR = (4, 0, 360)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verified_bundle(path):
    receipt = read_json(path / "transfer-receipt.json")
    if receipt["schema"] != 1 or receipt["protocol_sha256"] != digest(PLAN) or set(receipt["seeds"]) != {PEER, TARGET}:
        raise ValueError("Unexpected protocol or seed set in the transfer receipt")
    if any(row["path"] == "independent-development.json" for row in receipt["files"]):
        raise ValueError("This continuation expects a training-only transfer")
    verify(path, receipt["files"])
    return receipt


def protected_files(receipt):
    return [row for row in receipt["files"] if row["path"].startswith(PEER + "/") or (
        row["path"].startswith(TARGET + "/stage-") and int(row["path"].split("/stage-")[1].split("-")[0]) < STAGE)]


def cursor(state):
    return tuple(state[key] for key in ("stage", "epoch", "cursor"))


def remaining(position, plan):
    stage, epoch, archive = position
    per_epoch = 6 * plan["quotas"][STAGE]
    if position == (LIMIT, 0, 0):
        return 0
    if stage != STAGE or not 0 <= epoch < plan["epochs"] or not 0 <= archive <= per_epoch:
        raise ValueError("The target cursor is outside the approved Tier 5")
    return (plan["epochs"] - epoch) * per_epoch - archive


def verify_pair(run, approved, plan):
    verify(run, protected_files(approved))
    summaries = {seed: read_json(run / seed / "summary.json") for seed in (PEER, TARGET)}
    states = {seed: torch.load(run / seed / "progress.pt", map_location="cpu", weights_only=True)
              for seed in (PEER, TARGET)}
    excluded = set().union(*plan["archives"].values())
    peer, target = states[PEER], states[TARGET]
    left = remaining(cursor(target), plan)
    for seed, state in states.items():
        inspected = inspect_run(run / seed, approved["protocol_sha256"])
        if (state["config"] != approved["seeds"][seed]["config"] or state["history"] != summaries[seed]["history"]
                or not inspected["summary_matches_checkpoint"] or excluded & state["visits"].keys()
                or len(state["history"]) != state["stage"] or set(state["arms"]) != set(NAMES)
                or state["cuda_rng"].dtype != torch.uint8 or not state["cuda_rng"].numel()
                or state["execution"][-1]["runtime"]["device"] != "cuda"):
            raise ValueError(f"Checkpoint protocol, cursor, RNG or split isolation failed: {seed}")
        for arm in state["arms"].values():
            steps = [int(item["step"]) for item in arm["optimizer"]["state"].values()]
            if (not steps or max(steps) != arm["updates"]
                    or arm["scheduler"]["last_epoch"] != plan["epochs"] * state["stage"] + state["epoch"]):
                raise ValueError(f"Optimizer or scheduler cursor mismatch: {seed}")
    if cursor(peer) != (LIMIT, 0, 0) or cursor(target) < APPROVED_CURSOR:
        raise ValueError("The protected peer or approved starting cursor changed")
    if any(visits > peer["visits"].get(key, 0) for key, visits in target["visits"].items()):
        raise ValueError("The target visited archives outside the matched peer trajectory")
    if sum(peer["visits"].values()) - sum(target["visits"].values()) != left:
        raise ValueError("Durable archive exposures disagree with the remaining cursor")
    if cursor(target) == (LIMIT, 0, 0) and (target["visits"] != peer["visits"] or target["path_exposures"] != peer["path_exposures"]
                      or any(target["arms"][name]["updates"] != peer["arms"][name]["updates"] for name in NAMES)):
        raise ValueError("Tier 5 completed without a matched optimizer budget")
    if not promotable(list(summaries.values()), STAGE - 1):
        raise ValueError("The previous shared quality gate did not approve Tier 5")
    return target, summaries, left


def boundary_receipt(run, approved, plan):
    target, reports, left = verify_pair(run, approved, plan)
    complete = cursor(target) == (LIMIT, 0, 0)
    result = {"schema": 1, "protocol_sha256": approved["protocol_sha256"], "approved_source_receipt_sha256": APPROVED_RECEIPT,
              "protected_seed": PEER, "target_seed": TARGET, "tier_limit": LIMIT,
              "status": "matched_tier5_complete" if complete else "archive_boundary_pause", "target_cursor": cursor(target),
              "remaining_archive_visits": left, "tier6_authorized": False,
              "shared_gate_would_advance": promotable(list(reports.values()), STAGE) if complete else None,
              "target_progress_sha256": digest(run / TARGET / "progress.pt"),
              "protected_progress_sha256": digest(run / PEER / "progress.pt"),
              "target_updates_per_architecture": {name: arm["updates"] for name, arm in target["arms"].items()},
              "rng_sha256": {key: sha256(bytes(target[key])).hexdigest() for key in ("rng", "cuda_rng")},
              "target_presentations_per_architecture": target["path_exposures"]}
    return result


def run_worker(args, plan):
    command = worker_command(args, plan, int(TARGET.removeprefix("seed-")), "cuda:0", STAGE, args.seconds,
                             allow_runtime_transition=False)
    with (args.run / TARGET / "worker.log").open("a", encoding="utf-8") as log:
        with subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT) as worker:
            try:
                code = worker.wait()
            except KeyboardInterrupt:
                (args.run / "pause.request").touch()
                code = worker.wait()
    if code:
        raise RuntimeError("The single Tier 5 worker failed. Inspect its worker.log before resuming.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Original approved transfer")
    parser.add_argument("--resume-from", type=Path, help="Previous bounded Tier 5 transfer")
    parser.add_argument("--verify-export", type=Path, help="Verify a completed or paused export without using CUDA")
    parser.add_argument("--verify-only", action="store_true", help="Audit the approved input without using CUDA")
    parser.add_argument("--run", type=Path, help="New writable destination")
    parser.add_argument("--out", type=Path, help="New output transfer")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--seconds", type=int, default=MAX_SECONDS)
    parser.add_argument("--ram-mib", type=int, default=4500)
    parser.add_argument("--disk-mib", type=int, default=750)
    args = parser.parse_args()
    torch.set_num_threads(2)
    if digest(args.source / "transfer-receipt.json") != APPROVED_RECEIPT:
        parser.error("Original export differs from the approved Tier 5 starting point")
    approved = verified_bundle(args.source)
    plan = read_comparison_plan(PLAN)
    if args.verify_export or args.verify_only:
        check = args.verify_export or args.source
        if args.verify_export:
            verified_bundle(check)
        result = boundary_receipt(check, approved, plan)
        if args.verify_export:
            # JSON round-trips the zero-based cursor as a list.
            if read_json(check / "tier5-boundary.json") != json.loads(json.dumps(result)):
                raise ValueError("Exported boundary receipt does not match its checkpoints")
        print(json.dumps(result, indent=2))
        return
    if not args.run or not args.out or args.run.exists() or args.out.exists() or not 30 <= args.seconds <= MAX_SECONDS:
        parser.error("Provide fresh --run and --out directories and a 30-21600 second window")
    source = args.resume_from or args.source
    if args.resume_from:
        verified_bundle(source)
        if read_json(source / "tier5-boundary.json") != json.loads(json.dumps(boundary_receipt(source, approved, plan))):
            raise ValueError("Continuation boundary receipt does not match its checkpoints")
    target, _, _ = verify_pair(source, approved, plan)
    pending = cursor(target) != (LIMIT, 0, 0)
    if pending:
        available = host_available_bytes()
        if (available is not None and available < 1536 * 2**20) or disk_usage(args.run.parent).free < 2**30:
            raise RuntimeError("The host lacks the required memory or disk headroom")
        if runtime_identity(resolve_device("cuda:0")) != target["execution"][-1]["runtime"]:
            raise RuntimeError("Kaggle runtime differs from the saved CUDA runtime")
    restore(source, args.run)
    with campaign_lock(args.run / "supervisor.lock"):
        if pending:
            run_worker(args, plan)
        receipt = boundary_receipt(args.run, approved, plan)
        write_json(args.run / "tier5-boundary.json", receipt)
    make_bundle(args.run, args.out, data_manifest=args.source / "gnnet-data-manifest.json",
                reports=args.source / "benchmarks")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
