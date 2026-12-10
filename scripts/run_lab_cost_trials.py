"""Run or recover the local cost/sham experiment. This entry point can mutate the lab."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path

from impacttwin.config import settings
from impacttwin.services.cost_trial import BASE_COST, MODES, TRAFFIC_SHAM, CostTrial, save_report
from impacttwin.services.lab import LabAdapter


@contextmanager
def lab_lease(path):
    with path.open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--distro", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--packets", type=int, default=20)
    continuation = parser.add_mutually_exclusive_group()
    continuation.add_argument("--recover", action="store_true")
    continuation.add_argument("--resume", action="store_true")
    parser.add_argument("--mode", choices=(*MODES, TRAFFIC_SHAM), action="append",
                        help="Intervention or matched UDP sham, repeatable")
    args = parser.parse_args()
    if not 1 <= args.repetitions <= 5 or not 5 <= args.packets <= 30:
        parser.error("Use 1–5 repetitions and 5–30 probes per phase.")
    journal = Path(settings.data_dir).resolve() / "processed" / "lab"
    if args.out.resolve().parent != journal or args.out.suffix != ".json":
        parser.error(f"Trial evidence must use a .json file inside {journal}.")
    journal.mkdir(exist_ok=True, parents=True)
    with lab_lease(journal / "cost-trials.lock"):
        for path in journal.glob("*.json"):
            if path.resolve() != args.out.resolve() and json.loads(path.read_text(encoding="utf-8")).get("restoration_pending"):
                parser.error(f"Recover the pending intervention recorded in {path.name} first.")
        trial = CostTrial(LabAdapter(args.distro))
        modes = tuple(dict.fromkeys(args.mode or ("ospf_cost_change",)))
        if args.resume:
            if not args.out.is_file():
                parser.error("Missing journal for resume.")
            report = trial.run(args.out, args.repetitions, args.packets, modes, resume=True)
        elif args.out.exists():
            report = json.loads(args.out.read_text(encoding="utf-8"))
            if not args.recover or not report["restoration_pending"]:
                parser.error("Evidence already exists. Recover only a marked pending intervention.")
            expected = report["readiness"]["snapshot"]["routes"]
            trial.restore(report["trials"][-1]["action"])
            snapshot = trial.converge(expected, BASE_COST)
            _, _, verified = trial.verify_rebuilt()
            report.update(restoration_pending=False, recovered={"snapshot": snapshot, "readiness": verified})
            save_report(args.out, report)
        elif args.recover:
            parser.error("No pending evidence file.")
        else:
            report = trial.run(args.out, args.repetitions, args.packets, tuple(dict.fromkeys(args.mode or ["ospf_cost_change"])))
        print(json.dumps({"trials": len(report["trials"]), "restoration_pending": report["restoration_pending"]}))


if __name__ == "__main__":
    main()
