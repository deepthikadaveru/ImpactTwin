"""Profile and run GNNet comparison windows on private Kaggle resources."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from shutil import disk_usage
import subprocess
import sys
from time import perf_counter, process_time, sleep

import torch

from evaluate_gnnet_comparison import predict
from impacttwin.gnn.campaign_quality import build_candidate
from impacttwin.gnn.execution import move_tree, peak_resources, resolve_device, restore_rng, runtime_identity
from impacttwin.gnn.gnnet_audit import training_inventory
from prepare_gnnet_kaggle import NAMES, PLAN, STRESS, digest, make_bundle, write_json
from run_gnnet_quality_campaign import (
    campaign_lock, host_available_bytes, load_evaluation, one_update, peak_working_set, read_comparison_plan, visit_archive,
)
from supervise_gnnet_comparison import latest, promotable


def command(name, *args):
    return [sys.executable, "-u", str(Path(__file__).with_name(name)), *map(str, args)]


def profile(args, plan):
    torch.set_num_threads(plan["profile"]["choice"]["threads"])
    device = resolve_device(args.device)
    state = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    seed = state["config"]["initialization_seed"]
    if state["config"]["comparison_plan"] != digest(PLAN) or set(state["active"]) != set(NAMES):
        raise ValueError("Profile requires a trusted checkpoint from the frozen comparison")
    root, archives = training_inventory(args.data)
    reserved = {entry for names in plan["archives"].values() for entry in names}
    training = [p for p in archives if p.relative_to(root).as_posix() not in reserved]
    training.sort(key=lambda p: sha256(f"{plan['sampling_seed']}:{p.relative_to(root).as_posix()}".encode()).digest())
    training = training[:args.archives]
    if args.pin_memory and device.type != "cuda":
        raise ValueError("Pinned transfer profiling requires CUDA")

    def load(archive):
        timings = defaultdict(float)
        batches = list(visit_archive(archive, root, 0, plan["profile"]["choice"]["paths_per_scenario"],
                                     plan["sampling_seed"], timings))
        return batches, timings

    def inputs():
        if args.prefetch == 0:
            yield from map(load, training)
        else:
            with ThreadPoolExecutor(max_workers=args.prefetch) as pool:
                pending = [pool.submit(load, path) for path in training[:args.prefetch]]
                for index in range(len(training)):
                    batch = pending.pop(0).result()
                    next_index = index + args.prefetch
                    if next_index < len(training):
                        pending.append(pool.submit(load, training[next_index]))
                    yield batch

    timing = defaultdict(float)
    by_model = {}
    saved_calibration = state["calibration"]
    calibration = move_tree(saved_calibration, device)
    models, references = {}, {}
    for name in NAMES:
        saved = state["arms"][name]
        reference = build_candidate(name, state["config"]["hidden"], saved_calibration)
        reference.load_state_dict(saved["model"])
        references[name] = reference.eval()
        model = build_candidate(name, state["config"]["hidden"], saved_calibration).to(device)
        model.load_state_dict(saved["model"])
        optimizer = torch.optim.AdamW(model.parameters())
        optimizer.load_state_dict(saved["optimizer"])
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer)
        scheduler.load_state_dict(saved["scheduler"])
        models[name] = model, optimizer, scheduler
        for parameter, param_state in optimizer.state.items():
            if any(param_state[key].device != parameter.device for key in ("exp_avg", "exp_avg_sq")):
                raise ValueError("Adam moment placement differs from its model parameter")
    identity = runtime_identity(device)
    restore_rng(state, device, identity, allow_transition=True)

    def synchronize():
        if device.type == "cuda":
            torch.cuda.synchronize(device)

    def transfer(batch):
        if args.pin_memory:
            batch = [part.pin_memory() for part in batch]
            return tuple(part.to(device, non_blocking=True) for part in batch)
        return move_tree(batch, device)

    archive_names, scenarios, presentations = [], 0, 0
    start, cpu_start = perf_counter(), process_time()
    for path, (batches, counts) in zip(training, inputs(), strict=True):
        for key, seconds in counts.items():
            timing[key] += seconds
        archive_names.append(path.relative_to(root).as_posix())
        for meta, cpu_batch in batches:
            step = perf_counter()
            batch = transfer(cpu_batch)
            synchronize()
            timing["transfer_seconds"] += perf_counter() - step
            for name, (model, optimizer, _) in models.items():
                arm = by_model.setdefault(name, {"updates": 0, "maximum_prediction_difference": 0., "loss": None})
                if arm["updates"] == 0:
                    reference = predict(references[name], saved_calibration, [cpu_batch])
                    estimate = predict(model.eval(), saved_calibration, [cpu_batch])
                    torch.testing.assert_close(estimate, reference, atol=5e-5, rtol=1e-4)
                    arm["maximum_prediction_difference"] = float((estimate - reference).abs().max())
                model.train()
                tick = perf_counter()

                def timed(phase):
                    nonlocal tick
                    synchronize()
                    now = perf_counter()
                    if phase != "begin":
                        timing[phase] += now - tick
                    tick = now

                value = one_update(model, optimizer, batch, calibration, (0, 1, 2),
                                   timed if args.measure_phases else None)
                if value is not None:
                    if not torch.isfinite(torch.tensor(value)):
                        raise ValueError(f"Non-finite smoke loss for {name}")
                    arm["updates"] += 1
                    arm["loss"] = value
            presentations += len(cpu_batch[2])
            scenarios += 1
        checkpoint_start = perf_counter()
        portable = {name: move_tree((model.state_dict(), optimizer.state_dict(), scheduler.state_dict()), "cpu")
                    for name, (model, optimizer, scheduler) in models.items()}
        with BytesIO() as stream:
            torch.save(portable, stream)
        timing["checkpoint_serialization_seconds"] += perf_counter() - checkpoint_start
    synchronize()
    wall = perf_counter() - start
    dev_start = perf_counter()
    dev, _, _ = load_evaluation(args.data, plan["groups"]["selection"], "train", plan["archives"]["selection"])
    dev_decode = perf_counter() - dev_start
    dev_start = perf_counter()
    for model, _, _ in models.values():
        if not torch.isfinite(predict(model.eval(), saved_calibration, dev)).all():
            raise ValueError("Non-finite development estimates in profile")
    evaluation = perf_counter() - dev_start
    report = {"protocol_sha256": digest(PLAN), "source_progress_sha256": digest(args.checkpoint),
              "runtime": identity, "seed": seed, "position": {key: state[key] for key in ("stage", "epoch", "cursor")},
              "options": {"prefetch_workers": args.prefetch, "pin_memory": args.pin_memory,
                          "synchronized_phase_timing": args.measure_phases, "batch_paths": 24},
              "archives": archive_names, "scenarios": scenarios, "presentations_per_arm": presentations,
              "seconds": wall, "paths_per_second_per_arm": presentations / wall, "scenarios_per_second": scenarios / wall,
              "process_cpu_percent_of_one_core": 100 * (process_time() - cpu_start) / (perf_counter() - start),
              "selection_preparation_seconds": dev_decode, "selection_evaluation_seconds": evaluation,
              "phase_seconds": dict(timing), "architectures": by_model,
              "resources": {"peak_ram_bytes": peak_working_set() if os.name == "nt" else None, **peak_resources(device)},
              "restored_optimizer_scheduler_and_rng": True}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, report)
    print(json.dumps({key: report[key] for key in ("runtime", "seconds", "scenarios_per_second",
                     "paths_per_second_per_arm", "selection_evaluation_seconds")}), flush=True)


def worker_command(args, plan, seed, device, stage, seconds, *, allow_runtime_transition=True):
    choice = plan["profile"]["choice"]
    return command("run_gnnet_quality_campaign.py", "--comparison-plan", PLAN, "--data", args.data, "--manifest", STRESS,
                   "--out", args.run / f"seed-{seed}", "--quotas", *plan["quotas"], "--epochs", plan["epochs"],
                   "--sampling-seed", plan["sampling_seed"], "--initialization-seed", seed, "--threads", choice["threads"],
                   "--paths-per-scenario", choice["paths_per_scenario"], "--seconds", seconds, "--ram-mib", args.ram_mib,
                   "--disk-mib", args.disk_mib, "--stop-file", args.run / "pause.request", "--stop-after-stage", stage + 1,
                   "--device", device, "--live-progress",
                   *(["--resume-runtime"] if allow_runtime_transition else []))


def window(args, plan):
    deadline = perf_counter() + args.seconds
    seeds = plan["initialization_seeds"]
    if any(d.startswith("cuda") for d in args.devices):
        proof = json.loads(args.cuda_profile.read_text(encoding="utf-8")) if args.cuda_profile else {}
        if (proof.get("protocol_sha256") != digest(PLAN) or proof.get("runtime", {}).get("device") != "cuda"
                or set(proof.get("architectures", {})) != set(NAMES)
                or not all(arm.get("updates", 0) > 0 for arm in proof["architectures"].values())):
            raise ValueError("An actual four-architecture CUDA profile is required before a campaign window")
    if args.devices != ["cpu"] and (any(not d.startswith("cuda:") for d in args.devices)
            or len(set(args.devices)) != len(args.devices) or len(args.devices) > len(seeds)):
        raise ValueError("Use cpu, or one distinct cuda:N assignment per concurrent seed")
    with campaign_lock(args.run / "supervisor.lock"):
        reports = [latest(args.run / f"seed-{seed}") for seed in seeds]
        if any(r.get("config", {}).get("comparison_plan") != digest(PLAN) for r in reports):
            raise ValueError("Restore both verified seed directories before a window")
        for stage in range(len(plan["quotas"])):
            pending = [seed for seed, report in zip(seeds, reports, strict=True) if report["stage"] <= stage]
            for offset in range(0, len(pending), len(args.devices)):
                seconds = int(deadline - perf_counter())
                available = host_available_bytes()
                if (seconds < 30 or (args.run / "pause.request").exists()
                        or (available is not None and available < 1536 * 2**20) or disk_usage(args.run).free < 2**30):
                    print(json.dumps({"stop": "window_budget_or_resource_pause", "stage": stage}), flush=True)
                    return
                workers = []
                try:
                    for seed, device in zip(pending[offset:offset + len(args.devices)], args.devices):
                        log = args.run / f"seed-{seed}" / "worker.log"
                        env = os.environ.copy()
                        if device.startswith("cuda:"):
                            index = int(device.split(":")[1])
                            visible = env.get("CUDA_VISIBLE_DEVICES")
                            env["CUDA_VISIBLE_DEVICES"] = visible.split(",")[index] if visible else str(index)
                            device = "cuda:0"
                        with log.open("a", encoding="utf-8") as sink:
                            worker = subprocess.Popen(worker_command(args, plan, seed, device, stage, seconds),
                                                      stdout=sink, stderr=subprocess.STDOUT, env=env)
                        workers.append((seed, worker))
                    print(json.dumps({"stage": stage, "workers": {seed: proc.pid for seed, proc in workers}}), flush=True)
                    for _, worker in workers:
                        worker.wait()
                finally:
                    if any(worker.poll() is None for _, worker in workers):
                        (args.run / "pause.request").touch()
                        for _, worker in workers:
                            worker.wait()
                if any(worker.returncode for _, worker in workers):
                    raise RuntimeError("A training worker returned an error. See its worker log and durable cursor.")
                reports = [latest(args.run / f"seed-{seed}") for seed in seeds]
                if any(latest(args.run / f"seed-{seed}")["stage"] <= stage for seed, _ in workers):
                    print(json.dumps({"stop": "archive_boundary_pause", "stage": stage,
                        "statuses": {seed: latest(args.run / f"seed-{seed}")["status"] for seed, _ in workers}}), flush=True)
                    return
            final = stage + 1 == len(plan["quotas"])
            advance = not final and promotable(reports, stage)
            reason = "advance" if advance else "tier_budget_complete" if final else "quality_gate"
            row = {"stage": stage, "decision": reason, "protocol_sha256": digest(PLAN)}
            if advance:
                row["advanced_after_stage"] = stage
            else:
                row.update(stop=reason, completed_stage=stage)
            write_json(args.run / "window-gate.json", row)
            print(json.dumps(row), flush=True)
            if not advance:
                return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    benchmark = sub.add_parser("profile")
    benchmark.add_argument("--checkpoint", type=Path, required=True)
    benchmark.add_argument("--data", type=Path, required=True)
    benchmark.add_argument("--out", type=Path, required=True)
    benchmark.add_argument("--device", default="cpu")
    benchmark.add_argument("--archives", type=int, choices=range(1, 7), default=1)
    benchmark.add_argument("--prefetch", type=int, choices=(0, 1, 2), default=0)
    benchmark.add_argument("--pin-memory", action="store_true")
    benchmark.add_argument("--measure-phases", action="store_true")
    timed = sub.add_parser("window")
    timed.add_argument("--run", type=Path, required=True)
    timed.add_argument("--data", type=Path, required=True)
    timed.add_argument("--devices", nargs="+", default=["cpu"])
    timed.add_argument("--seconds", type=int, required=True)
    timed.add_argument("--ram-mib", type=int, default=4500)
    timed.add_argument("--disk-mib", type=int, default=750)
    timed.add_argument("--cuda-profile", type=Path)
    export = sub.add_parser("export")
    export.add_argument("--run", type=Path, required=True)
    export.add_argument("--out", type=Path, required=True)
    export.add_argument("--data-manifest", type=Path)
    export.add_argument("--reports", type=Path)
    args = parser.parse_args()
    plan = read_comparison_plan(PLAN)
    if args.mode == "profile":
        profile(args, plan)
    elif args.mode == "window":
        if args.seconds < 30 or min(args.ram_mib, args.disk_mib) < 1:
            parser.error("Require a bounded window and positive resource limits")
        window(args, plan)
    else:
        make_bundle(args.run, args.out, data_manifest=args.data_manifest, reports=args.reports)


if __name__ == "__main__":
    main()
