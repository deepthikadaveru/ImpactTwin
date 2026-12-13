"""Advance matched GNNet seeds serially through bounded, resumable stages."""
import argparse
import json
from pathlib import Path
from shutil import disk_usage
import subprocess
import sys
from time import monotonic

from run_gnnet_quality_campaign import campaign_lock, host_available_bytes, read_comparison_plan


def promotable(reports, stage):
    """Keep all architectures at matched budgets until a collective gate fails."""
    def passing(report, current):
        return {(name, target) for name, result in report["history"][current]["candidates"].items()
                for target, checks in result["best"]["checks"].items() if all(checks.values())}

    common = set.intersection(*(passing(report, stage) for report in reports))
    if not common:
        return False
    if stage == 0:
        return True

    def improves(report, arm, target):
        history = report["history"]
        current = history[stage]["candidates"][arm]["best"]
        previous = history[stage - 1]["candidates"][arm]["best"]
        if current["scores"]["core"][target]["mae"] > 1.15 * previous["scores"]["core"][target]["mae"]:
            return False
        return current["scores"]["core"][target]["mae"] < .995 * min(
            row["candidates"][arm]["best"]["scores"]["core"][target]["mae"] for row in history[:stage]
        )

    return any(all(improves(report, name, target) for report in reports) for name, target in common)


def latest(out):
    path = out / "summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def run(args, plan):
    start = monotonic()
    stop = args.out / "pause.request"
    children = [args.out / f"seed-{seed}" for seed in plan["initialization_seeds"]]
    for index in range(len(plan["quotas"])):
        for seed, out in zip(plan["initialization_seeds"], children, strict=True):
            status = latest(out)
            while status.get("stage", 0) <= index:
                available = host_available_bytes()
                remaining = int(args.total_seconds - (monotonic() - start))
                if stop.exists() or remaining < 30 or disk_usage(args.out).free < 2**30:
                    print(json.dumps({"stop": "requested_or_resource_budget", "stage": index}), flush=True)
                    return
                if available is not None and available < 1536 * 2**20:
                    print(json.dumps({"stop": "insufficient_host_memory", "available_bytes": available}), flush=True)
                    return
                choice = plan["profile"]["choice"]
                seconds = min(args.slice_seconds, remaining)
                command = [sys.executable, "-u", str(Path(__file__).with_name("run_gnnet_quality_campaign.py")),
                           "--comparison-plan", str(args.plan), "--out", str(out),
                           "--quotas", *map(str, plan["quotas"]), "--epochs", str(plan["epochs"]),
                           "--sampling-seed", str(plan["sampling_seed"]), "--initialization-seed", str(seed),
                           "--threads", str(choice["threads"]), "--paths-per-scenario", str(choice["paths_per_scenario"]),
                           "--seconds", str(seconds), "--ram-mib", "1400", "--disk-mib", "192",
                           "--stop-file", str(stop), "--stop-after-stage", str(index + 1)]
                out.mkdir(exist_ok=True)
                with (out / "worker.log").open("a", encoding="utf-8") as log:
                    worker = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
                    print(json.dumps({"stage": index, "seed": seed, "worker_pid": worker.pid,
                                      "log": str(out / "worker.log"), "command": command}), flush=True)
                    code = worker.wait()
                status = latest(out)
                resources = status.get("resources", {})
                wall_pause = (status.get("status") == "resource_pause" and resources["wall_seconds"] >= seconds
                              and (resources["peak_ram_bytes"] or 0) < 1400 * 2**20
                              and resources["bytes_written"] * 2 < 192 * 2**20)
                if code or status.get("stage", 0) <= index and (
                        not wall_pause):
                    print(json.dumps({"stop": "worker_failed_or_paused", "code": code,
                                      "status": status.get("status"), "seed": seed}), flush=True)
                    return
        reports = [latest(out) for out in children]
        if index + 1 == len(plan["quotas"]) or not promotable(reports, index):
            reason = "tier_budget_complete" if index + 1 == len(plan["quotas"]) else "quality_gate"
            print(json.dumps({"stop": reason, "completed_stage": index}), flush=True)
            return True
        print(json.dumps({"advanced_after_stage": index}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--total-seconds", type=int, default=14400)
    parser.add_argument("--slice-seconds", type=int, default=900)
    parser.add_argument("--evaluation-freeze", type=Path, help="Approved freeze for reserved evaluation")
    args = parser.parse_args()
    if min(args.total_seconds, args.slice_seconds) < 30:
        parser.error("At least 30 seconds per budget")
    plan = read_comparison_plan(args.plan)
    args.out.mkdir(parents=True, exist_ok=True)
    with campaign_lock(args.out / "supervisor.lock"):
        finished = run(args, plan)
    if finished and args.evaluation_freeze and not (args.out / "independent-development.json").exists():
        subprocess.run([sys.executable, str(Path(__file__).with_name("evaluate_gnnet_comparison.py")),
                        "--plan", str(args.plan), "--run", str(args.out), "--freeze", str(args.evaluation_freeze)], check=True)


if __name__ == "__main__":
    main()
