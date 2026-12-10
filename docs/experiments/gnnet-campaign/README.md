# Restartable train-only campaign prototype

[Quality-driven follow-up from `460bbdf`](quality.md) documents the bias diagnosis, matched architecture screen, automatic advancement and remaining barriers to a final fit.

The [requirements matrix](../../REQUIREMENTS_TRACEABILITY.md) still governs supported outputs. This milestone tests continuation and data flow with a shared-topology GraphSAGE probe. It makes no architecture selection. Comparisons still need the existing four architectures, traditional baselines for each target, and a network-specific reference where feasible. [Earlier architecture evidence](../gnnet-4032/README.md)

## Run and resume

```powershell
.\.venv\Scripts\python.exe scripts/train_gnnet_campaign.py --out <external-run-dir> --archives-per-size 1 2
```

Run the same command with the same output directory to resume. Use `--stop-after-archives 7` for a controlled pause. Each archive is a checkpoint transaction. A crash inside an archive replays that archive from the last committed weights, scheduler, RNG and exposure counters. Run one process per output directory. The inventory fingerprint covers archive paths and sizes, and rejects changes to the run configuration. Keep the raw archives and referenced topology/routing inputs immutable. Earlier single-output weights do not have compatible heads, preprocessing, optimizer state or cursor.

Nested stages take hash-ranked prefixes per training size and retain prior optimization state. One vectorized scenario update consumes multiple paths sharing one topology. Within each scenario the seeded path schedule avoids a repeat until all eligible ranks have been used. Successful updates account for unique paths, distinct scenarios, topology–routing pairs and valid labels per target. Inputs use configured features with fixed log transforms; labels are taken separately from simulator results. Delay and variance use nonnegative log-space estimates. Drop fraction uses a sigmoid probability and row-weighted fractional cross-entropy. Missing target entries do not contribute to loss. The cohort currently starts from delay-eligible paths, so other targets outside that mask would require a broader eligibility inventory before claiming complete per-target exposure.

The [CPU receipt](cpu-resume.json) records 450 updates on 5,400 unique paths from 300 scenarios across 216 topology–routing pairs. The uninterrupted run took 12.92 seconds on one thread and wrote a 75,783-byte checkpoint. Pausing after seven archived transactions and resuming produced bitwise identical weights, optimizer state, scheduler state, RNG state and exposure counts. These runs are engineering checks. Simple linear extrapolation from roughly 418 paths/s is about 115 hours for one pass over 173 million paths; it excludes larger-cohort effects, validation and architecture differences and is neither a resource limit nor a training sufficiency estimate.

Use `scripts/evaluate_gnnet_campaign.py --checkpoint <run>/campaign.pt --out <fresh-report.json>` to score the expanded official development manifest. It reports per-target MAE, RMSE, p95 absolute error and bias for the fixed core and stress groups. This milestone keeps evaluation separate from the training command and accesses no official test data.

The [development receipt](development.json) scored all 966 paths in 51.65 seconds. Core MAE was 0.7283 for delay in simulator time units, 0.8932 for the recorded variance field and 0.4317 for drop fraction. Core biases were +0.7052, +0.8925, and +0.4317. These large positive biases make the probe unsuitable as an accepted model. Before scaling, test target-aware initialization and compare shared versus single-target heads and train-only baselines with the same optimization budget. The census has many zero-loss paths, so the head's initialization and scoring under imbalance deserve direct checks. No numerical deployment thresholds or automatic architecture selection have been established.

## Next acceptance gate

Integrate stage-level development evaluation and best-checkpoint selection into the campaign. Set per-target operating-domain and quality thresholds against matched baseline and independent development evidence before enabling quality-driven advancement. Track rare joint cells and per-target unique exposure, measure parallel archive preparation, and compare single-target versus shared heads before architecture narrowing. Port and queue models require separate output identities. Stop progress for diagnosis when stress errors remain unacceptable or a target lacks evidence, regardless of training-loss trends. The current engine stops at the end of a configured engineering schedule and explicitly reports `deployment_ready: false`; it has no autonomous acceptance decision. Full official validation, final test, uncertainty, and deployment gates remain open.
