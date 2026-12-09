"""Run one predefined Windows CPU pilot arm and keep only compact evidence in the repo."""

import argparse
import contextlib
import ctypes
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from time import perf_counter, process_time


def peak_working_set():
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD),
                    ("peak_working_set", ctypes.c_size_t), ("remaining", ctypes.c_size_t * 7)]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    process = ctypes.windll.kernel32.GetCurrentProcess
    process.restype = wintypes.HANDLE
    query = ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not query(process(), ctypes.byref(counters), counters.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return counters.peak_working_set


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=Path("docs/experiments/gnnet-4032-protocol.json"))
    parser.add_argument("--arm", required=True)
    parser.add_argument("--work-dir", type=Path, required=True, help="Fresh directory for cache and checkpoints")
    parser.add_argument("--reports-dir", type=Path, default=Path("docs/experiments/gnnet-4032"))
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    arm = next((row for row in protocol["arms"] if row["name"] == args.arm), None)
    if arm is None:
        parser.error("arm is absent from the protocol")
    destination = args.reports_dir / f"{args.arm}.json"
    if destination.exists():
        parser.error(f"report already exists at {destination}; choose a fresh --reports-dir")
    if not args.worker:
        env = {**os.environ, "OMP_NUM_THREADS": str(protocol["cpu_threads"]),
               "MKL_NUM_THREADS": str(protocol["cpu_threads"]), "CUDA_VISIBLE_DEVICES": ""}
        subprocess.run([sys.executable, __file__, *sys.argv[1:], "--worker"], env=env,
                       timeout=protocol["wall_timeout_seconds"], check=True)
        return

    out = args.work_dir
    models, cache = out / "models", out / "cache"
    command = [
        "scripts/train_gnn.py", "--gnnet-root", "data", "--max-records", str(protocol["train_path_cap"]),
        "--paths-per-scenario", str(protocol["train_paths_per_scenario"]),
        "--train-archives-per-stratum", str(protocol["train_archives_per_size"]),
        "--validation-paths-per-scenario", str(protocol["validation_paths_per_scenario"]),
        "--validation-archives-per-stratum", str(protocol["validation_archives_per_setting_size_band"]),
        "--validation-seed", str(protocol["validation_seed"]),
        "--validation-sha256", protocol["validation_record_sha256"],
        "--sampling-seed", str(arm["sampling_seed"]), "--seed", str(arm["initialization_seed"]),
        "--order-seed", str(protocol["training_order_and_dropout_seed"]),
        "--compact-cache-dir", str(cache), "--epochs", str(protocol["maximum_epochs"]),
        "--early-stop-min-epochs", str(protocol["minimum_epochs"]),
        "--early-stop-patience", str(protocol["patience"]),
        "--early-stop-min-delta", str(protocol["minimum_mse_improvement"]),
        "--hidden", str(protocol["hidden"]), "--route-aware-rf", "--out", str(models),
    ]
    if "training_selection" in protocol:
        command.extend(["--training-selection", protocol["training_selection"],
                        "--sampling-method", arm["sampling_method"]])
    sys.argv = command
    wall, cpu = perf_counter(), process_time()
    with contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path(command[0], run_name="__main__")
    resources = {
        "wall_seconds": perf_counter() - wall, "cpu_seconds": process_time() - cpu,
        "peak_working_set_bytes": peak_working_set(),
        "cache_bytes": sum(p.stat().st_size for p in cache.iterdir()),
        "model_bytes": sum(p.stat().st_size for p in models.iterdir()),
    }
    report = json.loads((models / "model_comparison.json").read_text(encoding="utf-8"))
    records = report["models"]
    if len(records) != 6 or any(r["test_records"] != 0 or r.get("device", "cpu") != "cpu"
                                or r["fit_records"] != protocol["train_path_cap"] for r in records):
        raise RuntimeError("Pilot output did not use the required CPU and partition configuration")
    manifest = json.loads((models / "sampling_manifest.json").read_text(encoding="utf-8"))
    for split in manifest.values():
        ids = split.pop("sample_ids")
        split["records"] = len(ids)
        split["scenario_ids"] = list(dict.fromkeys(record.rsplit(":", 2)[0] for record in ids))
    local_paths = {str(cache): "<work-dir>/cache", str(models): "<work-dir>/models"}
    portable_command = [local_paths.get(value, value) for value in command]
    evidence = {"arm": arm, "command": portable_command, "resources": resources, "manifest": manifest, **report}
    args.reports_dir.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(evidence, stream, separators=(",", ":"), allow_nan=False)
    print(json.dumps({"report": str(destination), **resources}))


if __name__ == "__main__":
    main()
