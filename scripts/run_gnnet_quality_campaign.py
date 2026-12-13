"""Run a bounded, restartable architecture and quality campaign on official GNNet splits."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
import ctypes
from dataclasses import asdict
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
from shutil import disk_usage
import sys
from time import perf_counter, process_time, sleep

import numpy as np
import torch
from sklearn.ensemble import RandomForestRegressor

from impacttwin.gnn.campaign import TARGETS, make_batch, make_model, masked_loss
from impacttwin.gnn.campaign_quality import (
    LIMITS, SCALE_LIMITS, assess, assess_scale, build_candidate, decode, fit_calibration, forest_features, objective,
    score, standardized,
)
from impacttwin.gnn.execution import move_tree, peak_resources, resolve_device, restore_rng, runtime_identity, store_rng
from impacttwin.gnn.gnnet_audit import iter_archive, training_inventory
from impacttwin.gnn.load_loss import LoadLossPredictor
from impacttwin.gnn.models import MODEL_REGISTRY
from impacttwin.gnn.scenario_schedule import rotating_path_ranks
from run_gnnet_robustness import peak_working_set


CANDIDATES = {
    **{name: (name, (0, 1, 2)) for name in (*MODEL_REGISTRY, "RouteGRU")},
    **{f"GraphSAGE:{name}": ("GraphSAGE", (i,)) for i, name in enumerate(TARGETS)},
}
MATCHED_CANDIDATES = {f"{arch}:{TARGETS[i]}": (arch, (i,))
                      for arch in (*MODEL_REGISTRY, "RouteGRU") for i in (0, 1)}
PATIENCE = 3
MIN_DELTA = .005
IN_DOMAIN_STRESS = ("at_or_above_capacity", "long_train_routes")


def read_comparison_plan(path):
    with gzip.open(path, "rt", encoding="utf-8") as plan:
        return json.load(plan)


def host_available_bytes():
    if sys.platform.startswith("linux"):
        available = None
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                available = int(line.split()[1]) * 1024
                break
        candidates = [available] if available is not None else []
        for root, ceiling, used in [
            (Path("/sys/fs/cgroup"), "memory.max", "memory.current"),
            (Path("/sys/fs/cgroup/memory"), "memory.limit_in_bytes", "memory.usage_in_bytes"),
        ]:
            if (root / ceiling).is_file() and (root / used).is_file():
                limit = (root / ceiling).read_text().strip()
                if limit.isdecimal():
                    candidates.append(max(0, int(limit) - int((root / used).read_text())))
        return min(candidates) if candidates else None
    if os.name != "nt":
        return None
    # MEMORYSTATUSEX starts with two DWORDs, followed by seven 64-bit values.
    status = (ctypes.c_uint64 * 8)()
    status[0] = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Could not read host memory headroom")
    return status[2]


def publish_atomic(temporary, destination):
    for delay in (.05, .15, .4):
        try:
            temporary.replace(destination)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 33):
                raise
            sleep(delay)
    temporary.replace(destination)


def replace_saved(path, payload):
    temporary = path.with_suffix(".pending")
    torch.save(payload, temporary)
    publish_atomic(temporary, path)


@contextmanager
def campaign_lock(path):
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(f"Another process is using {path.parent}") from exc
        yield


def visit_archive(archive, root, visit, quota, seed, profile=None):
    decoded_at = perf_counter()
    for meta, data in iter_archive(archive, root, training_inputs=True):
        if profile is not None:
            profile["archive_decode_seconds"] += perf_counter() - decoded_at
        if meta.get("eligible"):
            prepared_at = perf_counter()
            ranks = rotating_path_ranks(meta["id"], meta["eligible"], quota, visit, seed)
            batch = make_batch(meta, data, ranks)
            if profile is not None:
                profile["feature_seconds"] += perf_counter() - prepared_at
            yield meta, batch
        decoded_at = perf_counter()


def load_development(data_root, manifest_file):
    with gzip.open(manifest_file, "rt", encoding="utf-8") as source:
        manifest = json.load(source)
    return load_evaluation(data_root, manifest, "validation")


def load_evaluation(data_root, manifest, split, allowed_archives=None, *, intensity_groups=False,
                    allow_labelled_test=False):
    splits = ("train", "validation", "test-with-labels") if allow_labelled_test else ("train", "validation")
    if manifest["split"] != split or split not in splits:
        raise ValueError("The requested evaluation partition is not enabled")
    requests = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for group, records in manifest["groups"].items():
        for identity, index in records:
            archive, row, _ = identity.rsplit(":", 2)
            requests[archive][int(row)][(identity, index)].add(group)
    root = data_root / ("gnnet-ch21-dataset-" + split)
    inventory = {p.relative_to(root).as_posix(): p for p in root.rglob("results_*.tar.gz")}
    if allowed_archives is not None and not requests.keys() <= set(allowed_archives):
        raise ValueError("Evaluation request outside its reserved archives")
    features, tags, identities = [], [], set()
    for archive, rows in sorted(requests.items()):
        for meta, data in iter_archive(inventory[archive], root, set(rows), training_inputs=True):
            selected = rows[int(meta["id"].rsplit(":", 2)[1])]
            lookup = {int(index): i for i, index in enumerate(data["index"])}
            keys = sorted(selected)
            if any(identity != meta["id"] or idx not in lookup for identity, idx in keys):
                raise ValueError(f"Validation identity or eligibility changed at {meta['id']}")
            ranks = [lookup[idx] for _, idx in keys]
            batch = make_batch(meta, data, ranks)
            features.append(batch)
            identities.add(meta["id"])
            for key, rank in zip(keys, ranks, strict=True):
                load = data["load_ratio"][rank]
                tags.append(selected[key] | {
                    "combined", f"setting:{archive.split('/')[0]}", f"nodes:{meta['n']}",
                    f"hops:{data['hops'][rank]}", f"load:{np.searchsorted([.5, .8, 1], load, side='right')}",
                })
                if split == "train":
                    tags[-1].add(f"archive:{archive}")
                if intensity_groups:
                    intensity = int(np.searchsorted([800, 1200, 1600], meta["intensity"], side="right"))
                    tags[-1].add(f"intensity:{intensity}")
    if len(tags) != manifest["records"]:
        raise ValueError("Missed frozen development paths")
    groups = {name: torch.tensor([name in row for row in tags]).numpy() for name in set().union(*tags)}
    return features, groups, len(identities)


def cached_development(data_root, manifest, cache):
    if cache is None:
        return load_development(data_root, manifest)
    root = data_root / "gnnet-ch21-dataset-validation"
    digest = sha256(manifest.read_bytes())
    for path in sorted(root.rglob("*")):
        if path.is_file():
            stat = path.stat()
            digest.update(f"{path.relative_to(root).as_posix()}:{stat.st_size}:{stat.st_mtime_ns}\n".encode())
    fingerprint = digest.hexdigest()
    if cache.is_file():
        stored = torch.load(cache, map_location="cpu", weights_only=True)
        if stored["schema"] != 1 or stored["fingerprint"] != fingerprint:
            raise ValueError("The development cache belongs to a different manifest or validation inventory")
        return stored["features"], {n: v.numpy() for n, v in stored["groups"].items()}, stored["scenarios"]
    features, groups, scenarios = load_development(data_root, manifest)
    cache.parent.mkdir(parents=True, exist_ok=True)
    replace_saved(cache, {"schema": 1, "fingerprint": fingerprint, "features": features,
                          "groups": {n: torch.from_numpy(v) for n, v in groups.items()}, "scenarios": scenarios})
    return features, groups, scenarios


def one_update(model, optimizer, batch, calibration, columns, timed=None):
    x, edges, y, valid = batch
    if not valid[:, list(columns)].any():
        return None
    optimizer.zero_grad(set_to_none=True)
    if timed:
        timed("begin")
    loss = objective(model(standardized(x, calibration), edges), y, valid, calibration, columns)
    if timed:
        timed("forward_seconds")
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 2, error_if_nonfinite=True)
    if timed:
        timed("backward_seconds")
    optimizer.step()
    if timed:
        timed("optimizer_seconds")
    return float(loss.detach())


def sanity(arch, columns, batches, calibration, hidden, seed):
    torch.manual_seed(seed)
    model = build_candidate(arch, hidden, calibration)
    model.eval()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.01)
    losses = []
    for step in range(81):
        if step in (0, 80):
            with torch.inference_mode():
                losses.append(float(torch.stack([
                    objective(model(standardized(x, calibration), edges), y, valid, calibration, columns)
                    for x, edges, y, valid in batches
                ]).mean()))
        if step < 80:
            one_update(model, optimizer, batches[step % len(batches)], calibration, columns)
    return {"initial": losses[0], "after": losses[1], "passed": losses[1] < .8 * losses[0]}


def diagnose(batches, calibration, hidden, seed):
    x, edges, y, valid = next(batch for batch in batches if (batch[2][:, 2] > 0).any())
    torch.manual_seed(seed)
    old = make_model(hidden).eval()
    new = build_candidate("GraphSAGE", hidden, calibration).eval()
    old_logits = old(x, edges).detach().requires_grad_()
    new_logits = new(standardized(x, calibration), edges).detach().requires_grad_()
    old_pred = torch.column_stack((torch.expm1(torch.nn.functional.softplus(old_logits[:, :2])),
                                  old_logits[:, 2].sigmoid()))
    old_gradient, = torch.autograd.grad(masked_loss(old_logits, y, valid), old_logits)
    new_gradient, = torch.autograd.grad(objective(new_logits, y, valid, calibration, (0, 1, 2)), new_logits)
    return {
        "old_zero_logit_prediction": [1, 1, .5], "observed_batch_mean": y.mean(0).tolist(),
        "old_prediction_mean": old_pred.mean(0).tolist(),
        "new_prediction_mean": decode(new_logits, calibration).mean(0).tolist(),
        "old_mean_logit_gradient": old_gradient.mean(0).tolist(),
        "new_mean_logit_gradient": new_gradient.mean(0).tolist(),
        "raw_train_means": calibration["raw_mean"].tolist(), "train_positive": calibration["positive"],
        "train_observed": calibration["observed"], "train_positive_rate": float(calibration["positive_rate"]),
        "train_feature_mean": calibration["x_mean"].tolist(), "train_feature_scale": calibration["x_scale"].tolist(),
        "target_log_center": calibration["y_mean"].tolist(), "target_log_scale": calibration["y_scale"].tolist(),
    }


def train_baselines(fit, dev, calibration, y, valid, groups, seed, *, detailed=False):
    x_fit = torch.cat([forest_features(b[0]) for b in fit]).numpy()
    y_fit = torch.cat([b[2] for b in fit]).numpy()
    masks = torch.cat([b[3] for b in fit]).numpy()
    x_dev = torch.cat([forest_features(b[0]) for b in dev]).numpy()
    predicted = torch.empty_like(y)
    for col in range(len(TARGETS)):
        model = RandomForestRegressor(n_estimators=64, min_samples_leaf=5, random_state=seed, n_jobs=1)
        keep = masks[:, col]
        predicted[:, col] = torch.from_numpy(model.fit(x_fit[keep], y_fit[keep, col]).predict(x_dev))
    zero_drop = calibration["raw_median"].clone()
    zero_drop[2] = 0
    return {name: score(value.expand_as(y), y, valid, groups, detailed=detailed) for name, value in {
        "mean": calibration["raw_mean"], "median": calibration["raw_median"], "zero_drop": zero_drop,
        "forest": predicted,
    }.items()}


def load_reference(fit, dev, target, valid, groups):
    def features(batches):
        return [torch.cat(values).numpy() for values in zip(*[
            (x[:, 0, 16], x[:, 0, 7] - 1, torch.full((len(x),), x.shape[1])) for x, _, _, _ in batches
        ], strict=True)]

    labels = torch.cat([b[2][:, 2] for b in fit]).numpy()
    observed = torch.cat([b[3][:, 2] for b in fit]).numpy()
    load, hops, nodes = features(fit)
    model = LoadLossPredictor.fit(load[observed], labels[observed], hops[observed], nodes[observed])
    estimates, flags = model.predict(*features(dev))
    issued = np.isfinite(estimates)
    predictions = target.clone()
    predictions[:, 2] = torch.from_numpy(np.nan_to_num(estimates))
    masks = valid.clone()
    masks[:, 2] &= torch.from_numpy(issued)
    scores = score(predictions, target, masks, groups)
    return {"model": asdict(model), "support_flags": {n: int(v.sum()) for n, v in flags.items()},
            "groups": {n: {"issued": int((mask & issued).sum()), "total": int(mask.sum()),
                            "score": scores[n].get("drop_fraction")} for n, mask in groups.items()},
            "positive": scores["drop:positive"].get("drop_fraction"),
            "zero": scores["drop:zero"].get("drop_fraction")}


def promote_matched(source, name, config):
    previous = torch.load(source, map_location="cpu", weights_only=True)
    previous_config = previous["config"]
    required = ("sampling_seed", "initialization_seed", "hidden", "paths_per_scenario", "inventory", "manifest")
    if (not previous_config.get("matched") or previous["stage"] != 1
            or any(config[key] != previous_config[key] for key in required)
            or config["quotas"][0] <= previous_config["quotas"][0]):
        raise ValueError("Promotion needs a completed matched checkpoint and a strictly wider compatible cohort")
    row = previous["history"][0]["candidates"][name]["best"]
    _, columns = MATCHED_CANDIDATES[name]
    strong = assess_scale(row["scores"], previous["baselines"]["forest"], columns)
    if not row["passed"] or not all(all(checks.values()) for checks in strong.values()):
        raise ValueError(f"{name} did not clear its matched promotion gates")
    selected = source.parent / f"stage-0-{name.replace(':', '-')}.pt"
    best = torch.load(selected, map_location="cpu", weights_only=True)
    if best["config"] != previous_config or best["name"] != name:
        raise ValueError("Selected weights do not belong to the matched run")
    state = {key: previous[key] for key in ("calibration", "baselines", "diagnosis", "sanity", "routing", "unique_paths",
                                          "unique_scenarios", "path_exposures", "target_exposures", "positive_exposures")}
    # Four optimization passes reused one fixed set of path identities.
    state.update(config=config, active=[name], stage=0, epoch=0, cursor=0, history=[],
                 visits=dict.fromkeys(previous["visits"], 1),
                 arms={name: {"model": best["model"], "best_score": None, "best": None, "stale": 0,
                              "updates": row["updates"], "sum_loss": 0., "batches": 0, "curve": []}})
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--manifest", type=Path, default=Path("docs/experiments/gnnet-constrained/development.json.gz"))
    parser.add_argument("--development-cache", type=Path, help="Optional reusable tensor cache of frozen development paths")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--quotas", type=int, nargs="+", required=True)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--paths-per-scenario", type=int, default=12)
    parser.add_argument("--sampling-seed", type=int, default=20261209)
    parser.add_argument("--initialization-seed", type=int, default=20261210)
    parser.add_argument("--hidden", type=int, default=16)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--seconds", type=int, default=900)
    parser.add_argument("--ram-mib", type=int, default=2500)
    parser.add_argument("--disk-mib", type=int, default=128)
    parser.add_argument("--pause-after-archives", type=int)
    parser.add_argument("--extend-quotas", action="store_true", help="Allow a strict extension of a saved quota prefix")
    parser.add_argument("--matched", action="store_true", help="Compare all per-target architectures on one fixed cohort")
    parser.add_argument("--promote-matched", type=Path, help="Continue from a completed matched run's progress checkpoint")
    parser.add_argument("--candidate", choices=tuple(MATCHED_CANDIDATES))
    parser.add_argument("--comparison-plan", type=Path)
    parser.add_argument("--stop-after-stage", type=int, help="Return at this one-based stage boundary")
    parser.add_argument("--stop-file", type=Path, help="Pause after the current archive when this file exists")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--resume-runtime", action="store_true", help="Allow a recorded runtime transition on a frozen comparison")
    parser.add_argument("--live-progress", action="store_true", help="Publish a compact event after each committed archive")
    args = parser.parse_args()
    if (args.quotas != sorted(set(args.quotas)) or min(args.quotas) < 1 or args.epochs < 4
            or min(args.paths_per_scenario, args.hidden, args.threads, args.seconds, args.ram_mib, args.disk_mib) < 1
            or (args.pause_after_archives is not None and args.pause_after_archives < 1)
            or (args.matched and (len(args.quotas) != 1 or args.promote_matched))
            or (args.comparison_plan and (args.matched or args.promote_matched))
            or bool(args.promote_matched) != bool(args.candidate)):
        parser.error("Require increasing positive quotas, at least four epochs and positive resource limits")
    if args.resume_runtime and not args.comparison_plan:
        parser.error("A cross-runtime resume requires the frozen comparison protocol")
    args.out.mkdir(parents=True, exist_ok=True)
    with campaign_lock(args.out / "progress.lock"):
        run(args, parser)


def run(args, parser):
    torch.set_num_threads(args.threads)
    device = resolve_device(getattr(args, "device", "cpu"))
    allow_transition = getattr(args, "resume_runtime", False)
    execution = runtime_identity(device)
    start, cpu = perf_counter(), process_time()
    root, inventory = training_inventory(args.data)
    groups = defaultdict(list)
    inventory_hash = sha256()
    for archive in inventory:
        relative = archive.relative_to(root).as_posix()
        inventory_hash.update(f"{relative}:{archive.stat().st_size}\n".encode())
        groups[archive.parent.name].append(archive)
    plan = read_comparison_plan(args.comparison_plan) if args.comparison_plan else None
    if plan:
        roles = plan["archives"]
        reserved = {path for paths in roles.values() for path in paths}
        if (set(roles) != {"selection", "calibration", "evaluation"}
                or len(reserved) != sum(map(len, roles.values()))
                or not reserved <= {p.relative_to(root).as_posix() for p in inventory}):
            parser.error("Holdout archives must be distinct official train archives")
        if (args.quotas != plan["quotas"] or args.epochs != plan["epochs"]
                or args.sampling_seed != plan["sampling_seed"] or args.initialization_seed not in plan["initialization_seeds"]
                or any(getattr(args, k) != plan["profile"]["choice"][k]
                       for k in ("threads", "paths_per_scenario"))):
            parser.error("Comparison run differs from the frozen protocol")
        groups = {size: [p for p in archives if p.relative_to(root).as_posix() not in reserved]
                  for size, archives in groups.items()}
    if max(args.quotas) > min(map(len, groups.values())):
        parser.error("Quota exceeds an official train size stratum")
    rank = lambda p: sha256(f"{args.sampling_seed}:{p.relative_to(root).as_posix()}".encode()).digest()
    ranked = {size: sorted(archives, key=rank) for size, archives in sorted(groups.items())}
    stages = [[p for i in range(q) for archives in ranked.values() for p in archives[i:i+1]] for q in args.quotas]
    candidates = MATCHED_CANDIDATES if args.matched else CANDIDATES
    if plan:
        candidates = {arch: (arch, (0, 1, 2)) for arch in MODEL_REGISTRY}
    if args.promote_matched:
        candidates = {args.candidate: MATCHED_CANDIDATES[args.candidate]}
    config = {key: getattr(args, key) for key in
              ("quotas", "epochs", "paths_per_scenario", "sampling_seed", "initialization_seed", "hidden", "threads")}
    config.update(schema=1, inventory=inventory_hash.hexdigest(), manifest=sha256(args.manifest.read_bytes()).hexdigest(),
                  torch=str(torch.__version__), limits=LIMITS, patience=PATIENCE, min_delta=MIN_DELTA,
                  candidates=list(candidates), optimizer_lr=.003, scheduler_factor=.5)
    if args.matched:
        config["matched"] = True
    if args.promote_matched:
        config["promoted_from"] = {"path": args.promote_matched.as_posix(),
                                   "sha256": sha256(args.promote_matched.read_bytes()).hexdigest(),
                                   "candidate": args.candidate}
    checkpoint = args.out / "progress.pt"
    if plan:
        config["comparison_plan"] = sha256(args.comparison_plan.read_bytes()).hexdigest()
        dev, dev_groups, scenarios = load_evaluation(
            args.data, plan["groups"]["selection"], "train", roles["selection"])
    else:
        dev, dev_groups, scenarios = cached_development(args.data, args.manifest, args.development_cache)
    preparation = perf_counter() - start
    y, valid = [torch.cat([b[i] for b in dev]) for i in (2, 3)]
    fixed = {}
    if args.matched:
        fitted_bytes = 0
        for archive in stages[0]:
            batches = list(visit_archive(archive, root, 0, args.paths_per_scenario, args.sampling_seed))
            fitted_bytes += sum(t.numel() * t.element_size() for _, batch in batches for t in batch)
            if fitted_bytes > args.ram_mib * 2**20 // 4:
                parser.error("Fixed-cohort tensors exceed one quarter of the process memory budget")
            fixed[archive] = batches
    if checkpoint.exists():
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        last_runtime = state["execution"][-1]["runtime"] if state.get("execution") else None
        if allow_transition or last_runtime == execution:
            # The original version remains in the frozen configuration. Record the current one in execution history.
            config["torch"] = state["config"]["torch"]
        if state["config"] != config:
            previous = state["config"]["quotas"]
            extension = len(previous) < len(args.quotas) and args.quotas[:len(previous)] == previous
            if not args.extend_quotas or not extension or dict(config, quotas=previous) != state["config"]:
                parser.error("Resume configuration or inventory changed")
            state["config"] = config
    elif args.promote_matched:
        state = promote_matched(args.promote_matched, args.candidate, config)
    else:
        # Use one archive per size for train-only calibration and reference
        # baselines, even if the first optimization tier is wider.
        fit = ([batch for rows in fixed.values() for _, batch in rows] if fixed else
               [batch for archive in stages[0][:len(ranked)] for _, batch in visit_archive(
                   archive, root, 0, args.paths_per_scenario, args.sampling_seed)])
        calibration = fit_calibration(fit)
        control = [batch for batch in fit if (batch[2][:, 2] > 0).any()][:4] + fit[::max(1, len(fit)//4)][:4]
        sanity_checks = {name: sanity(arch, columns, control, calibration, args.hidden, args.initialization_seed)
                         for name, (arch, columns) in candidates.items()}
        state = {"config": config, "calibration": calibration,
                 "baselines": train_baselines(fit, dev, calibration, y, valid, dev_groups, args.sampling_seed,
                                              **({"detailed": True} if plan else {})),
                 "diagnosis": diagnose(fit, calibration, args.hidden, args.initialization_seed),
                 "sanity": sanity_checks, "active": list(candidates) if plan else
                 [n for n, r in sanity_checks.items() if r["passed"]],
                 "stage": 0, "epoch": 0, "cursor": 0, "visits": {}, "arms": {}, "history": [], "routing": {},
                 "unique_paths": 0, "unique_scenarios": 0, "path_exposures": 0,
                 "target_exposures": [0, 0, 0], "positive_exposures": 0}
        if plan:
            state["load_reference"] = load_reference(fit, dev, y, valid, dev_groups)
        if fixed:
            state["load_reference"] = load_reference(fit, dev, y, valid, dev_groups)
            state["matched_archives"] = [archive.relative_to(root).as_posix() for archive in fixed]
        if not state["active"]:
            replace_saved(checkpoint, state)
    calibration = state["calibration"]
    device_calibration = move_tree(calibration, device) if device.type == "cuda" else calibration
    arms = {}
    for name in state["active"]:
        arch, _ = candidates[name]
        torch.manual_seed(args.initialization_seed)
        model = build_candidate(arch, args.hidden, calibration).to(device)
        optimizer = torch.optim.AdamW(model.parameters(), lr=config["optimizer_lr"])
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=config["scheduler_factor"], patience=1)
        arms[name] = model, optimizer, scheduler
        arm = state["arms"].setdefault(name, {"best_score": None, "best": None, "stale": 0, "updates": 0,
                                               "sum_loss": 0., "batches": 0, "curve": []})
        if "model" in arm:
            model.load_state_dict(arm["model"])
        if "optimizer" in arm:
            optimizer.load_state_dict(arm["optimizer"])
            scheduler.load_state_dict(arm["scheduler"])
    restore_rng(state, device, execution, allow_transition=allow_transition)
    state.setdefault("scale_checks", {})
    if state.setdefault("scale_limits", SCALE_LIMITS) != SCALE_LIMITS:
        parser.error("Resume scale quality limits changed")

    def persist():
        store_rng(state, device)
        for name in state["active"]:
            model, optimizer, scheduler = arms[name]
            model_state, optimizer_state = model.state_dict(), optimizer.state_dict()
            if device.type == "cuda":
                model_state, optimizer_state = move_tree((model_state, optimizer_state), "cpu")
            state["arms"][name].update(model=model_state, optimizer=optimizer_state,
                                       scheduler=scheduler.state_dict())
        replace_saved(checkpoint, state)

    def resources():
        return {"wall_seconds": perf_counter() - start, "cpu_seconds": process_time() - cpu,
                "peak_ram_bytes": peak_working_set() if os.name == "nt" else None,
                "bytes_written": sum(p.stat().st_size for p in args.out.iterdir() if p.is_file()),
                **peak_resources(device)}

    def publish(status):
        report = {key: state[key] for key in ("config", "diagnosis", "sanity", "baselines", "history",
                                              "unique_paths", "path_exposures", "target_exposures", "positive_exposures")}
        report.update(status=status, stage=state["stage"], epoch=state["epoch"], cursor=state["cursor"],
                      unique_scenarios=state["unique_scenarios"], routing_pairs=len(state["routing"]),
                      validation_paths=len(y), validation_scenarios=scenarios,
                      validation_preparation_seconds=preparation, deployment_ready=False,
                      resources=resources(), active=state["active"], execution=state["execution"],
                      scale_checks=state["scale_checks"], scale_limits=state["scale_limits"],
                      partial_curves={n: state["arms"][n]["curve"] for n in state["active"]})
        if plan:
            report["load_reference"] = state["load_reference"]
            report["parameters"] = {name: sum(p.numel() for p in model.parameters())
                                    for name, (model, _, _) in arms.items()}
        if fixed:
            report.update(load_reference=state["load_reference"], matched_archives=state["matched_archives"])
        temp = args.out / "summary.tmp"
        temp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        publish_atomic(temp, args.out / "summary.json")

    if plan and args.stop_after_stage is not None and state["stage"] >= args.stop_after_stage:
        publish("stage_boundary")
        return
    committed = 0
    while state["active"] and state["stage"] < len(stages):
        if not plan and state["history"] and args.quotas[state["stage"]] > 9 and str(state["stage"]) not in state["scale_checks"]:
            previous = state["history"][-1]["candidates"]
            checks = {name: assess_scale(previous[name]["best"]["scores"], state["baselines"]["forest"],
                                         candidates[name][1]) for name in state["active"]}
            state["scale_checks"][str(state["stage"])] = checks
            state["active"] = [name for name, result in checks.items() if all(
                all(target.values()) for target in result.values())]
            persist()
            if not state["active"]:
                break
        usage = resources()
        if plan:
            available = host_available_bytes()
            if args.stop_file and args.stop_file.exists():
                persist()
                publish("requested_pause")
                return
            if available is not None and available < 1024 * 2**20:
                persist()
                publish("host_memory_pause")
                return
        if (usage["wall_seconds"] >= args.seconds or (usage["peak_ram_bytes"] or 0) >= args.ram_mib * 2**20
                or usage["bytes_written"] * 2 >= args.disk_mib * 2**20 or disk_usage(args.out).free < 2**30):
            persist()
            publish("resource_pause")
            return
        archives = stages[state["stage"]]
        if state["cursor"] < len(archives):
            archive = archives[state["cursor"]]
            key = archive.relative_to(root).as_posix()
            visits = state["visits"].get(key, 0)
            batches = fixed[archive] if fixed else visit_archive(archive, root, visits, args.paths_per_scenario, args.sampling_seed)
            for meta, batch in batches:
                paths = len(batch[2])
                state["unique_scenarios"] += int(visits == 0)
                state["path_exposures"] += paths
                state["unique_paths"] += paths * (visits == 0) if fixed else max(0, min(paths, meta["eligible"] - visits * paths))
                state["routing"][meta["structure"] + ":" + meta["routing"]] = True
                state["target_exposures"] = [a + b for a, b in zip(state["target_exposures"], batch[3].sum(0).tolist(), strict=True)]
                state["positive_exposures"] += int(((batch[2][:, 2] > 0) & batch[3][:, 2]).sum())
                update_batch = move_tree(batch, device) if device.type == "cuda" else batch
                for name in state["active"]:
                    model, optimizer, _ = arms[name]
                    model.train()
                    step_start = perf_counter()
                    loss = one_update(model, optimizer, update_batch, device_calibration, candidates[name][1])
                    if loss is not None:
                        arm = state["arms"][name]
                        arm["sum_loss"] += loss
                        arm["batches"] += 1
                        arm["updates"] += 1
                        if plan:
                            arm["update_seconds"] = arm.get("update_seconds", 0) + perf_counter() - step_start
            state["visits"][key] = visits + 1
            state["cursor"] += 1
            persist()
            committed += 1
            if getattr(args, "live_progress", False):
                print(json.dumps({"event": "archive_committed", "seed": args.initialization_seed,
                    "stage": state["stage"], "epoch": state["epoch"], "cursor": state["cursor"],
                    "archives_in_epoch": len(archives), "unique_paths": state["unique_paths"],
                    "presentations_per_arm": state["path_exposures"], "scenarios": state["unique_scenarios"],
                    "elapsed_seconds": perf_counter() - start, "checkpoint": checkpoint.name,
                    "train_loss": {name: arm["sum_loss"] / arm["batches"] for name, arm in state["arms"].items()
                                   if arm["batches"]}}), flush=True)
            if committed == args.pause_after_archives:
                publish("requested_pause")
                return
            continue
        for name in state["active"]:
            model, optimizer, scheduler = arms[name]
            arm = state["arms"][name]
            model.eval()
            before = perf_counter()
            with torch.inference_mode():
                pred = torch.cat([decode(model(standardized(x.to(device), device_calibration), edges.to(device)),
                                         device_calibration).cpu() for x, edges, _, _ in dev])
            inference = perf_counter() - before
            scores = score(pred, y, valid, dev_groups, **({"detailed": True} if plan else {}))
            obj, checks = assess(scores, state["baselines"]["mean"], state["baselines"]["median"], candidates[name][1],
                                 *([IN_DOMAIN_STRESS] if plan else []))
            passed = all(all(item.values()) for item in checks.values())
            scheduler.step(obj)
            row = {"epoch": state["epoch"] + 1, "objective": obj, "checks": checks, "passed": passed,
                   "scores": {k: v for k, v in scores.items() if k in
                              ("core", "combined", "over_six_hops", "at_or_above_capacity", "at_least_200_nodes",
                               "drop:positive", "drop:zero")},
                   "training_loss": arm["sum_loss"] / arm["batches"], "lr": optimizer.param_groups[0]["lr"],
                   "inference_seconds": inference, "updates": arm["updates"]}
            if plan:
                row.update(update_seconds=arm["update_seconds"], scores=scores)
            arm["curve"].append(row)
            arm["sum_loss"], arm["batches"] = 0., 0
            best = arm["best_score"]
            # Prefer a gate-passing checkpoint, then its normalized objective.
            if best is None or (passed and not arm["best_row"]["passed"]) or (
                    passed == arm["best_row"]["passed"] and obj < best - MIN_DELTA):
                arm.update(best_score=obj, best={k: v.detach().cpu().clone() for k, v in model.state_dict().items()},
                           best_row=dict(row, scores=scores, unique_paths_at_selection=state["unique_paths"],
                                         path_exposures_at_selection=state["path_exposures"],
                                         scenarios_at_selection=state["unique_scenarios"],
                                         routing_pairs_at_selection=len(state["routing"])), stale=0)
            else:
                arm["stale"] += 1
        state["epoch"] += 1
        state["cursor"] = 0
        if state["epoch"] >= args.epochs or (not plan and not fixed and state["epoch"] >= 4 and
                all(state["arms"][n]["stale"] >= PATIENCE for n in state["active"])):
            survivors = []
            decisions = {}
            for name in state["active"]:
                model, optimizer, scheduler = arms[name]
                arm = state["arms"][name]
                best = arm["best_row"]
                decisions[name] = {"best": best, "curve": arm["curve"], "advanced": best["passed"]}
                replace_saved(args.out / f"stage-{state['stage']}-{name.replace(':', '-')}.pt",
                              {"config": config, "calibration": calibration, "name": name, "model": arm["best"],
                               "execution": state["execution"]})
                if plan:
                    # Keep the common optimizer trajectory for matched updates.
                    # The inference snapshot above remains the selected epoch.
                    survivors.append(name)
                    arm.update(best_score=None, best=None, stale=0, curve=[])
                elif best["passed"]:
                    survivors.append(name)
                    model.load_state_dict(arm["best"])
                    # Start the larger-cohort stage from the selected weights
                    # with fresh moments and plateau state.
                    optimizer = torch.optim.AdamW(model.parameters(), lr=config["optimizer_lr"])
                    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=config["scheduler_factor"], patience=1)
                    arms[name] = model, optimizer, scheduler
                    arm.update(best_score=None, best=None, stale=0, curve=[])
            state["history"].append({"quota": args.quotas[state["stage"]], "epochs": state["epoch"],
                                     "candidates": decisions, "unique_paths": state["unique_paths"],
                                     "path_exposures": state["path_exposures"], "archives_seen": len(state["visits"])})
            state["active"] = survivors
            state["stage"] += 1
            state["epoch"] = 0
        persist()
        publish("running")
        print(json.dumps({"stage": state["stage"], "epoch": state["epoch"], "active": state["active"],
                          "unique_paths": state["unique_paths"]}), flush=True)
        if plan and args.stop_after_stage is not None and state["stage"] >= args.stop_after_stage:
            publish("stage_boundary")
            return
    publish("budget_finished" if state["active"] else "quality_blocked")


if __name__ == "__main__":
    main()
