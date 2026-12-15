"""Audit or prepare an approved independent-development freeze without reading labels."""
import argparse
import json
from pathlib import Path

import torch

from evaluate_gnnet_comparison import DEFAULT_STRESS_MANIFEST, file_sha, select_checkpoint
from run_gnnet_quality_campaign import campaign_lock, read_comparison_plan, host_available_bytes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",type=Path,required=True)
    parser.add_argument("--run",type=Path,required=True)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--stress-manifest",type=Path,default=DEFAULT_STRESS_MANIFEST)
    parser.add_argument("--audit-only",action="store_true",help="Verify snapshots and exposure without authorizing evaluation.")
    parser.add_argument("--training-decision",default="",
                        help="Record the approved decision to stop/hold training at the selected matched tier.")
    parser.add_argument("--approve-independent-development",action="store_true")
    args=parser.parse_args()
    if args.audit_only and (args.out or args.approve_independent_development or args.training_decision):
        parser.error("An audit-only run prints evidence and cannot issue an evaluation freeze.")
    if not args.audit_only and (not args.approve_independent_development or not args.out):
        parser.error("Explicit independent-development approval is required.")
    if not args.audit_only and not args.training_decision.strip():
        parser.error("Provide a meaningful training decision.")
    plan=read_comparison_plan(args.plan)
    protocol=file_sha(args.plan)
    with campaign_lock(args.run/"supervisor.lock"):
        runs=[args.run/f"seed-{seed}" for seed in plan["initialization_seeds"]]
        summaries=[json.loads((run/"summary.json").read_text()) for run in runs]
        shared=min(len(s["history"]) for s in summaries)
        if not shared or any(s["config"]["comparison_plan"]!=protocol for s in summaries):
            raise ValueError("No matched completed tiers for this protocol.")
        reserved=set().union(*plan["archives"].values())
        freeze={"schema":1,"decision":"freeze_selection","scope":"independent_development",
                "protocol_sha256":protocol,"shared_completed_tiers":shared,
                "stress_manifest_sha256":file_sha(args.stress_manifest),
                "training_decision":args.training_decision.strip(),"seeds":{},
                "isolation_note":"Known parity-test access to 25/results_25_400-2000_19575_19599.tar.gz row 2; no scores emitted. Report sensitivity excluding this archive."}
        for run,summary in zip(runs,summaries,strict=True):
            available=host_available_bytes()
            if available is not None and available<1536*2**20:
                raise RuntimeError("Need at least 1.5 GiB available for checkpoint audit.")
            state=torch.load(run/"progress.pt",map_location="cpu",weights_only=True)
            if set(state["visits"]) & reserved:
                raise ValueError("Training exposure overlaps reserved cohorts.")
            del state
            checkpoints={}
            for name in summary["config"]["candidates"]:
                stage,best=select_checkpoint(summary,name,shared)
                checkpoints[name]={"stage":stage,"epoch":best["epoch"],
                    "sha256":file_sha(run/f"stage-{stage}-{name}.pt")}
            freeze["seeds"][run.name]={"summary_sha256":file_sha(run/"summary.json"),
                                      "progress_sha256":file_sha(run/"progress.pt"),"checkpoints":checkpoints}
        if args.audit_only:
            print(json.dumps(freeze | {"scope":"metadata_preflight","decision":"no_evaluation_authorization",
                                       "training_decision":None},indent=2,allow_nan=False))
            return
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open("x",encoding="utf-8") as handle:
            json.dump(freeze,handle,indent=2,allow_nan=False)
            handle.write("\n")
    print(f"Independent-development freeze written: {args.out}. No reserved outcomes opened.")


if __name__=="__main__":
    main()
