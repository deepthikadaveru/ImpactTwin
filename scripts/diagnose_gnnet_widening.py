"""Compare replay versus new archives and two learning rates from the same checkpoint."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import torch

from impacttwin.gnn.campaign import TARGETS
from impacttwin.gnn.campaign_quality import build_candidate, decode, score, standardized
from impacttwin.gnn.gnnet_audit import training_inventory
from run_gnnet_quality_campaign import cached_development, one_update, visit_archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoints", type=Path, required=True)
    parser.add_argument("--development-cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    start = perf_counter()
    data = Path("data")
    root, inventory = training_inventory(data)
    dev, groups, _ = cached_development(
        data, Path("docs/experiments/gnnet-constrained/development.json.gz"), args.development_cache)
    target, mask = [torch.cat([b[i] for b in dev]) for i in (2, 3)]
    checkpoint = {
        col: torch.load(args.checkpoints / f"stage-2-GraphSAGE-{TARGETS[col]}.pt", weights_only=True, map_location="cpu")
        for col in (0, 1)
    }
    cfg = checkpoint[0]["config"]
    seed = cfg["sampling_seed"]
    rank = lambda p: sha256(f"{seed}:{p.relative_to(root).as_posix()}".encode()).digest()
    strata = defaultdict(list)
    for archive in inventory:
        strata[archive.parent.name].append(archive)
    ranked = [sorted(archives, key=rank) for _, archives in sorted(strata.items())]
    cohorts = {"replay": [(row[8], 0) for row in ranked], "new": [(row[9], 0) for row in ranked]}
    results = {}
    for name, archives in cohorts.items():
        batches = [batch for archive, visit in archives for _, batch in visit_archive(archive, root, visit, 12, seed)]
        load = torch.cat([b[0][:, 0, 16] for b in batches])
        y = torch.cat([b[2] for b in batches])
        summary = {"paths": len(y), "archives": [p.relative_to(root).as_posix() for p, _ in archives],
                   "high_load": int((load >= 1).sum()), "mean_targets": y.mean(0).tolist(),
                   "p95_targets": y.quantile(.95, dim=0).tolist(), "arms": {}}
        for col, state in checkpoint.items():
            cal = state["calibration"]
            name_target = TARGETS[col]
            summary["arms"][name_target] = {}
            for lr in (.003, .0003):
                torch.manual_seed(cfg["initialization_seed"])
                model = build_candidate("GraphSAGE", cfg["hidden"], cal)
                model.load_state_dict(state["model"])
                opt = torch.optim.AdamW(model.parameters(), lr=lr)
                model.eval()
                with torch.inference_mode():
                    initial = torch.cat([decode(model(standardized(x, cal), edge), cal) for x, edge, _, _ in dev])
                model.train()
                losses = [one_update(model, opt, batch, cal, (col,)) for batch in batches]
                model.eval()
                with torch.inference_mode():
                    pred = torch.cat([decode(model(standardized(x, cal), edge), cal) for x, edge, _, _ in dev])
                report = score(pred, target, mask, groups)
                summary["arms"][name_target][str(lr)] = {
                    "initial_core_mae": score(initial, target, mask, groups)["core"][name_target]["mae"],
                    "core": report["core"][name_target], "long": report["over_six_hops"][name_target],
                    "load": report["at_or_above_capacity"][name_target],
                    "training_loss": sum(losses) / len(losses)}
        results[name] = summary
    with args.out.open("x", encoding="utf-8") as result:
        json.dump({"cohorts": results, "wall_seconds": perf_counter() - start}, result, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
