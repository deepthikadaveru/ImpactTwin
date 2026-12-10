"""Resume a GNNet run after a wall-clock pause without resetting its checkpoint."""

import argparse
import ctypes
import json
import os
from pathlib import Path
from shutil import disk_usage
import subprocess
import sys


def wait_for_windows_process(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    process = kernel.OpenProcess(0x00100000, False, pid)
    if not process:
        if ctypes.get_last_error() == 87:
            return  # The previous process has already exited.
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if kernel.WaitForSingleObject(process, 0xFFFFFFFF) != 0:
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--wait-pid", type=int)
    parser.add_argument("--previous-seconds", type=int, required=True)
    parser.add_argument("--seconds", type=int, default=540)
    parser.add_argument("--slices", type=int, default=1)
    parser.add_argument("--development-cache", type=Path, required=True)
    args = parser.parse_args()
    if min(args.previous_seconds, args.seconds, args.slices) < 1:
        parser.error("Session budgets and slice count must be positive")
    if args.wait_pid is not None:
        if os.name != "nt":
            parser.error("--wait-pid is supported on Windows")
        wait_for_windows_process(args.wait_pid)

    last_budget = args.previous_seconds
    for _ in range(args.slices):
        report = json.loads((args.out / "summary.json").read_text(encoding="utf-8"))
        usage = report["resources"]
        if report["status"] != "resource_pause" or usage["wall_seconds"] < last_budget:
            return
        if ((usage["peak_ram_bytes"] or 0) >= 2500 * 2**20 or usage["bytes_written"] * 2 >= 128 * 2**20
                or disk_usage(args.out).free < 2**30):
            return
        config = report["config"]
        command = [sys.executable, "-u", str(Path(__file__).with_name("run_gnnet_quality_campaign.py")),
                   "--out", str(args.out), "--development-cache", str(args.development_cache),
                   "--seconds", str(args.seconds), "--quotas", *map(str, config["quotas"])]
        for field in ("epochs", "sampling_seed", "initialization_seed", "paths_per_scenario", "hidden", "threads"):
            command.extend(("--" + field.replace("_", "-"), str(config[field])))
        if config.get("matched"):
            command.append("--matched")
        if promoted := config.get("promoted_from"):
            command.extend(("--promote-matched", promoted["path"], "--candidate", promoted["candidate"]))
        subprocess.run(command, check=True)
        last_budget = args.seconds


if __name__ == "__main__":
    main()
