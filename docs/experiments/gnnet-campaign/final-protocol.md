# GNNet four-model campaign, first locked protocol

Primary domain is GNNet 25–50-node simulator scenarios. This first comparison uses the verified 18-feature configuration-only path contract and the four original architectures, with a shared three-target objective per architecture. Input directions are recorded in the pre-training audit. Changing direction or feature semantics requires a fresh, controlled comparison. The official labelled test is outside all commands.

An archive is the split unit. Reserve two archives per size for each of checkpoint selection, uncertainty calibration and independent in-domain evaluation. All 36 are excluded from fitting, scaling, normalization and baseline fitting. Their names overlap none of the visited keys in the five historical progress files. Earlier exploratory/scratch experiments did not retain an exhaustive exposure ledger, so independence is claimed for the fresh runs only. No claim is made that all reserved routing configurations are absent from training. Four prescribed scenarios per archive contribute a 24-path uniform core plus deterministic configured high-load (ratio ≥1) and long-route (≥4 hops) supplements. The compressed manifest freezes all path identities, groups, archive names, seeds and CPU profile.

All four models train together in one worker, with the same archive order, 24 rotating paths per eligible scenario and four passes per tier. The two independent initialization seeds share an identical training cohort and are run serially at each stage. Starting LR .003, plateau factor .5, patience one and gradient cap 2. Save the best epoch for inference and continue from the stage-end optimizer state, preserving exact matched updates and avoiding the previous optimizer reset. The profile selected two threads and 24 paths per scenario. The final prefix can visit all 4,764 eligible training archives (119,100 scenarios after excluding the 900 reserved scenarios), subject to the gates and bounded runtime.

At each epoch, score mean delay, delay variance and drop fraction on selection data. The initial promotion gate requires the same architecture/target to pass in both seeds. The target must improve MAE versus the specified fitted constant by 8%, keep absolute bias within 70% of reference MAE and hold p95 and stress MAE to at most 112% of the train-mean reference. Both stress groups require at least 20 paths. Loss also needs a 2% improvement in balanced positive/zero-loss MAE. After the initial tier, at least one common qualified architecture/target must improve its previous best core MAE by over 0.5% in both seeds while respecting the deterioration check. Report all four architectures at each completed budget. The initial calibration/forest and configured-load baseline use the same first-visit train subcohort for both seeds. These are fixed development references. A forest refit to the full observed tier budget is required before a final fair model-versus-baseline claim.

The independent in-domain groups and official larger-network stress benchmark are reserved for evaluation after checkpoint selection. All group metrics carry archive membership. Model qualification, paired-change accuracy, queue and port heads, and receiver goodput require separate evidence. This first protocol does not certify a final architecture winner or transfer to FRR.

The evaluator compares the best selection checkpoint per architecture and seed through their last common completed tier. It uses archive-max residuals for nominal 90% intervals on separate calibration archives, then reports coverage and width on the independent archives. It also checks whether each evaluation archive provides a pair with identical topology, routing and capacity configuration but a changed traffic matrix. For compatible pairs it reports archive-level delta MAE and nonzero direction agreement on fixed common paths. These are paired simulated traffic replacements. Other intervention types and SLA thresholds require their own evidence and acceptance rules.

The complete-network adapter reads only the topology reference and traffic configuration members, then uses the same feature builder as training. It produces all four models' prototype path estimates and deltas for a directed capacity proposal, with a coarse training-domain guard and no claim of measured proposed-state outcomes. The evaluator attempts this on an actual 25-node reserved configuration after independent scoring.

```powershell
$env:PYTHONPATH='backend'
$env:OMP_NUM_THREADS='2'
$env:MKL_NUM_THREADS='2'
.\.venv\Scripts\python.exe -u scripts/supervise_gnnet_comparison.py --plan docs/experiments/gnnet-campaign/final-protocol.json.gz --out data/processed/gnnet-final-comparison --total-seconds 14400 --slice-seconds 900
```

Use the same command and output directory to resume. Supervisor logs report each worker PID, command and result. Each seed writes `summary.json`, `progress.pt`, selected tier snapshots and `worker.log`. The supervisor starts no worker below 1.5 GiB free RAM. Workers check a 1 GiB host floor, 1,400 MiB process ceiling, 192 MiB output budget and 1 GiB free disk between archive transactions. To pause safely, create `data/processed/gnnet-final-comparison/pause.request`, then wait for the worker to publish its cursor. Remove that sentinel before resuming. If the comparison stops on a quality gate, preserve the outputs and diagnose the recorded reason before changing the protocol.

## Launch receipt

- 12 December 2026. Detached supervisor launcher PID **3208**, supervisor Python PID **26556**, initial worker launcher PID **44948**, initial worker Python PID **51556**. The launch snapshot had **3,612,120 KiB free RAM**. All five ImpactTwin FRR containers were stopped after verifying that no journal marked restoration pending.
- Two CPU threads with 24 paths per update took **0.414 s** for 288 path presentations per model across the four models, versus **1.067 s** with one thread and **0.803 s** with four. The 48-path setting was faster in the isolated profile, and 24 was chosen for more scenario updates per path budget. Preparing the profiling archive took **2.69 s** separately.
- The evaluator launcher PID **18516** waits on launcher **3208** and requires a terminal quality or tier gate. Command was `python -u scripts/evaluate_gnnet_comparison.py --plan docs/experiments/gnnet-campaign/final-protocol.json.gz --run data/processed/gnnet-final-comparison --wait-supervisor 3208`. Expected outputs are `independent-development.json` and `complete-network-demo.json`. The first supervisor was already running when the evaluator was added. Future supervisor invocations call it after the terminal gate themselves.
- Logs under the run directory are `supervisor.log`, `supervisor.stderr.log`, `evaluation.log`, and `evaluation.stderr.log`. Keep snapshots and bulky per-path products local. Use the project's existing feature branch for versioned code, the compact protocol and evaluated receipts.

### First completed seed

Seed 20261212 completed tier zero in 290.19 wall s. Each arm received 1,800 optimizer updates, all on the same 43,200 distinct paths across 450 scenarios and 265 topology–routing pairs. Peak worker RAM was 533.47 MB. Seed 20261214 started next under worker launcher PID 40092. These are first-seed checkpoint-selection scores, before the independent evaluation.

| Architecture | Selected epoch | Delay MAE | Delay variance MAE | Loss-fraction MAE |
| --- | ---: | ---: | ---: | ---: |
| GraphSAGE | 4 | .03330 | .00740 | .00104 |
| ChebNet | 4 | .03699 | .00750 | .00086 |
| ResGatedGCN | 4 | .03591 | .00759 | .00076 |
| GraphTransformer | 2 | .03834 | .00863 | .00103 |

All regression checks passed for the first seed. ResGatedGCN's loss tail missed the gate despite its lowest aggregate loss MAE. GraphTransformer's selected checkpoint had 900 updates and 21,600 path presentations, while its full arm used 1,800 updates. This is a selection snapshot and a matched optimization-budget experiment.

The complete-network smoke used `25/results_25_400-2000_19575_19599.tar.gz:2:19577` and changed directed link 0→2 to 12,000 in archive capacity units. All four models emitted baseline and proposed-state estimates and deltas for **600 active paths each**. The source loader opened no outcome member. Local output `demo-smoke.json` contains version hashes and per-path support flags.

```powershell
.\.venv\Scripts\python.exe scripts/predict_gnnet_scenario.py --plan docs/experiments/gnnet-campaign/final-protocol.json.gz --seed-run data/processed/gnnet-final-comparison/seed-20261212 --stage 0 --nodes 25 --suggest-capacity-change --out data/processed/gnnet-final-comparison/demo-smoke.json
```
