"""Run a restartable CPU engineering campaign on nested official-train archives."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import torch

from impacttwin.gnn.campaign import TARGETS, make_batch, make_model, masked_loss, restore_checkpoint, save_checkpoint
from impacttwin.gnn.gnnet_audit import iter_archive, training_inventory
from impacttwin.gnn.scenario_schedule import rotating_path_ranks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--archives-per-size", type=int, nargs="+", required=True)
    parser.add_argument("--paths-per-scenario", type=int, default=12)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--hidden", type=int, default=8)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--stop-after-archives", type=int, help="Exit cleanly after this many committed archives in this invocation")
    args = parser.parse_args()
    quotas = args.archives_per_size
    if (quotas != sorted(quotas) or min(quotas) < 1 or min(args.paths_per_scenario, args.hidden, args.threads) < 1
            or (args.stop_after_archives is not None and args.stop_after_archives < 1)):
        parser.error("Archive quotas must be positive and nondecreasing; other counts must be positive")
    torch.set_num_threads(args.threads)
    root, inventory = training_inventory(args.root)
    digest = sha256()
    groups = defaultdict(list)
    for archive in inventory:
        name = archive.relative_to(root).as_posix()
        digest.update(f"{name}:{archive.stat().st_size}\n".encode())
        groups[archive.parent.name].append(archive)
    if max(quotas) > min(map(len, groups.values())):
        parser.error("Requested archive quota exceeds a training stratum")
    ranked = {
        size: sorted(archives, key=lambda p: sha256(f"{args.seed}:{p.relative_to(root).as_posix()}".encode()).digest())
        for size, archives in groups.items()
    }
    config = {"inventory_path_size_sha256": digest.hexdigest(), "quotas": quotas,
              "paths_per_scenario": args.paths_per_scenario, "seed": args.seed, "hidden": args.hidden,
              "threads": args.threads, "torch_version": str(torch.__version__), "targets": list(TARGETS),
              "learning_rate": .001, "scheduler_step": 1000, "scheduler_gamma": .9}
    args.out.mkdir(parents=True, exist_ok=True)
    checkpoint = args.out / "campaign.pt"
    torch.manual_seed(args.seed)
    model = make_model(args.hidden)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config["learning_rate"])
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=config["scheduler_step"], gamma=config["scheduler_gamma"])
    progress = {"stage": 0, "archive": 0, "updates": 0, "path_exposures": 0, "unique_paths": 0,
                "scenario_visits": {}, "target_exposures": [0] * len(TARGETS),
                "routing_pairs": {}, "last_archive": None}
    if checkpoint.exists():
        progress = restore_checkpoint(checkpoint, config, model, optimizer, scheduler)
    started = perf_counter()
    committed = 0
    model.train()
    for stage in range(progress["stage"], len(quotas)):
        archives = sorted(p for paths in ranked.values() for p in paths[:quotas[stage]])
        for index in range(progress["archive"], len(archives)):
            archive = archives[index]
            archive_started = perf_counter()
            loss_sum = 0.0
            batches = 0
            for meta, data in iter_archive(archive, root, training_inputs=True):
                if not meta.get("eligible"):
                    continue
                identity = meta["id"]
                visits = progress["scenario_visits"].get(identity, 0)
                ordinals = rotating_path_ranks(identity, meta["eligible"], args.paths_per_scenario, visits, args.seed)
                features, edges, targets, mask = make_batch(meta, data, ordinals)
                optimizer.zero_grad(set_to_none=True)
                loss = masked_loss(model(features, edges), targets, mask)
                if not torch.isfinite(loss):
                    raise ValueError(f"Nonfinite optimization loss at {identity}")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 2, error_if_nonfinite=True)
                optimizer.step()
                scheduler.step()
                loss_sum += float(loss.detach())
                batches += 1
                progress["scenario_visits"][identity] = visits + 1
                progress["routing_pairs"][meta["structure"] + ":" + meta["routing"]] = True
                progress["updates"] += 1
                progress["path_exposures"] += len(ordinals)
                progress["unique_paths"] += max(0, min(len(ordinals), meta["eligible"] - visits * len(ordinals)))
                progress["target_exposures"] = [a+b for a, b in zip(progress["target_exposures"], mask.sum(0).tolist(), strict=True)]
            progress["stage"], progress["archive"] = (stage, index + 1) if index + 1 < len(archives) else (stage + 1, 0)
            event = {"stage": stage, "archive": archive.relative_to(root).as_posix(), "batches": batches,
                     "mean_training_loss": loss_sum / batches if batches else None,
                     "archive_wall_seconds_before_checkpoint": perf_counter() - archive_started}
            progress["last_archive"] = event
            save_checkpoint(checkpoint, config, model, optimizer, scheduler, progress)
            print(json.dumps(event), flush=True)
            committed += 1
            if args.stop_after_archives == committed:
                break
        if args.stop_after_archives == committed:
            break
    result = {"status": "engineering_schedule_finished" if progress["stage"] == len(quotas) else "paused",
              "deployment_ready": False, "config": config,
              "completed_archive_stages": progress["stage"], "next_archive": progress["archive"],
              "updates": progress["updates"], "path_exposures": progress["path_exposures"],
              "unique_paths": progress["unique_paths"], "unique_scenarios": len(progress["scenario_visits"]),
              "routing_pairs": len(progress["routing_pairs"]),
              "valid_target_exposures": dict(zip(TARGETS, progress["target_exposures"], strict=True)),
              "invocation_wall_seconds": perf_counter() - started, "checkpoint_bytes": checkpoint.stat().st_size,
              "quality_gates": "not_evaluated"}
    (args.out / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
