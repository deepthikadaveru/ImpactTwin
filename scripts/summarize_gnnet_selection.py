"""Summarize equal-budget per-target architecture comparisons across train cohorts."""

import argparse
import json
from pathlib import Path
from statistics import mean, stdev

from impacttwin.gnn.campaign import TARGETS
from impacttwin.gnn.campaign_quality import assess_scale


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in args.runs]
    if len(runs) < 2:
        parser.error("Require at least two independently sampled runs")
    configs = [dict(run["config"]) for run in runs]
    seeds = [cfg.pop("sampling_seed") for cfg in configs]
    if len(set(seeds)) != len(seeds) or any(cfg != configs[0] for cfg in configs):
        parser.error("Runs must differ in sampling seed and have the same remaining configuration")
    if not configs[0].get("matched") or any(len(r["history"]) != 1 for r in runs):
        parser.error("Require completed single-tier matched reports")
    references = [run["history"][0]["candidates"] for run in runs]
    if any(rows.keys() != references[0].keys() for rows in references) or any(
        run["unique_paths"] != runs[0]["unique_paths"] for run in runs
    ):
        parser.error("Candidate set or path budget differs")
    overlaps = {f"{a}:{b}": len(set(left["matched_archives"]) & set(right["matched_archives"]))
                for i, (a, left) in enumerate(zip(seeds, runs, strict=True))
                for b, right in list(zip(seeds, runs, strict=True))[i+1:]}
    targets = {}
    for col, target in enumerate(TARGETS[:2]):
        results = []
        for name in refs_for_target(references[0], target):
            trials = []
            for seed, run, rows in zip(seeds, runs, references, strict=True):
                best = rows[name]["best"]
                scores = best["scores"]
                forest = run["baselines"]["forest"]
                strong = assess_scale(scores, forest, (col,))[target]
                trials.append({"seed": seed, "model": scores["core"][target], "forest": forest["core"][target],
                               "epoch": best["epoch"], "development_checks": best["checks"][target],
                               "strong_baseline_checks": strong, "inference_seconds": best["inference_seconds"]})
            maes = [t["model"]["mae"] for t in trials]
            eligible = all(all(row["strong_baseline_checks"].values()) and
                           all(row["development_checks"].values()) for row in trials)
            results.append({"architecture": name.split(":")[0], "mae_mean": mean(maes), "mae_sd": stdev(maes),
                            "passed_both_cohorts": eligible, "runs": trials})
        targets[target] = sorted(results, key=lambda row: (not row["passed_both_cohorts"], row["mae_mean"]))
    with args.out.open("x", encoding="utf-8") as output:
        json.dump({"matched_paths": runs[0]["unique_paths"], "scenarios_per_run": runs[0]["unique_scenarios"],
                   "archive_overlap": overlaps, "targets": targets, "deployment_ready": False},
                  output, indent=2, allow_nan=False)


def refs_for_target(reference, target):
    return [name for name in reference if name.partition(":")[2] == target]


if __name__ == "__main__":
    main()
