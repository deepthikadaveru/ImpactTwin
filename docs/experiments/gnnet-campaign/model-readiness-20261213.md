# GNNet model readiness on 13 December 2026

## Checkpoint integrity and training state

All 69 files in the Kaggle transfer receipt matched their SHA-256 and size. Restored copies keep both progress files, all 36 selected snapshots, optimizer and scheduler states, CPU and CUDA RNG state, normalization, and the archive exposure histories. The source export remains in `data/processed/kaggle-final-export/impacttwin-train-private-export`. The restored run is `data/processed/gnnet-validation-20261213/restored`.

| Initialization seed | Completed tiers | Saved stage/epoch/archive cursor | Archive visits | Distinct scenarios | Presentations per architecture |
| --- | ---: | --- | ---: | ---: | ---: |
| 20261212 | 5 | 5/0/0 | 14,280 | 60,000 | 8,568,000 |
| 20261214 | 4 | 4/0/360 | 5,040 | 21,900 | 3,024,000 |

Stages and epochs in the cursor are zero-based. The count is 19,320 archive visits and 46,368,000 presentations across the two seeds and four architectures. Scenarios can overlap between seeds. `window-gate.json` records the last shared gate, which authorized advancement after Tier 4. The supervisor log records a resource pause for seed 20261214 during Tier 5. The durable cursors and matching summaries establish the later per-seed work. Tier 5 has no shared result or terminal gate.

## Development replay

The locked selection cohort has 1,774 paths across 48 scenarios and 12 archives, including a 1,152-path core. It covers 25–50 nodes. The replay verified the hashes of the 12 selection archives and six first-visit baseline fitting archives. The same four complete tiers had equal per-epoch optimizer updates across architectures and seeds. Checkpoint selection uses the locked policy, which prefers a gate-passing epoch, then minimizes the saved joint objective through the last common tier. All 36 exported snapshots reproduced their recorded per-target checks. The largest CPU-versus-recorded core MAE difference was `2.61 × 10⁻⁸`.

| Architecture | Delay MAE, mean ± SD | Delay variance MAE, mean ± SD | Loss fraction MAE, mean ± SD |
| --- | ---: | ---: | ---: |
| GraphSAGE | 0.022574 ± 0.001886 | 0.004386 ± 0.000165 | 0.000628 ± 0.000151 |
| ChebNet | 0.021142 ± 0.001174 | 0.004615 ± 0.000819 | 0.000418 ± 0.000053 |
| ResGatedGCN | **0.018057 ± 0.002842** | 0.004281 ± 0.000106 | 0.000500 ± 0.000201 |
| GraphTransformer | 0.019896 ± 0.001092 | **0.003905 ± 0.000124** | **0.000351 ± 0.000015** |
| Existing Random Forest reference | 0.022863 | 0.004843 | 0.000350 |
| Existing configured-load loss reference | — | — | 0.000332 |
| Fixed train-mean reference | 0.097205 | 0.017801 | 0.003680 |
| Fixed train-median reference | 0.090548 | 0.014111 | 0.002229 |

Seed variation is the sample standard deviation from two initialization seeds on the same selection cases. Delay uses simulator time units and variance uses squared units. The forest and load-based reference were reproduced on their original 3,600 fit paths. Their sample budget is smaller than the GNNs’ budget. The load-based curve issued all 1,152 core estimates in this replay. GraphTransformer had better core loss RMSE than the forest in both seeds, even though the average MAE favored the fixed baselines. These results support retaining both loss baselines and the GraphTransformer candidate.

The JSON report contains all requested metrics and validation slices by node count, hop count, scenario intensity, configured path load, loss state, archive and locked stress group. It preserves the per-seed learning curves, selected checkpoint epochs, SHA-256 values, bias and inference timing. R² and WAPE are undefined where their denominators are zero. The highest-load bucket, configured path load at or above capacity, was the highest-error supported slice for the leading candidate on each respective target. It included 186 paths in the combined selection cohort. In that slice, delay MAE was 0.168–0.179 for ResGatedGCN and loss MAE was 0.00728–0.00960 for GraphTransformer. The scope of this result is 25–50-node selection data. Larger-network stress performance and long-route transfer await their approved evaluation.

## Paired configuration changes

The exploratory pairing searched the same 12 selection archives. It takes the first stable, configuration-compatible pair per archive and intervention type in archive row order, with a deterministic 24-path draw on common eligible endpoints. It requires matching topology and routing; traffic replacements keep directed capacities fixed. A capacity-only pair requires unchanged raw traffic configuration. The search found ten traffic-matrix pairs across ten archives and zero clean capacity-only pairs. Metrics below summarize the two selected checkpoints for the leading neural architecture on each absolute target. A no-change forecast is the delta baseline.

| Target and candidate | Delta MAE by seed | No-change MAE | Direction agreement | Largest-change F1 |
| --- | --- | ---: | --- | --- |
| Delay · ResGatedGCN | 0.02472 / 0.02212 | 0.11714 | 83.8% / 91.7% | 0.767 / 0.800 |
| Variance · GraphTransformer | 0.00685 / 0.00692 | 0.02266 | 92.9% / 88.8% | 0.733 / 0.767 |
| Loss fraction · GraphTransformer | 0.00118 / 0.00108 | 0.00682 | 100.0% / 72.9% | 0.659 / 0.615 |

Each seed scored the same 240 paired path observations. Direction agreement uses observed nonzero changes, which numbered 48 for loss. The affected-flow proxy compares the largest nonzero magnitude quartile within each archive and includes ties at the cutoff. Magnitude error and signed bias are recorded separately in JSON. The pairs represent simulator traffic-matrix replacements. They provide development evidence for change ranking and magnitude, with no validated SLA threshold, per-intervention uncertainty, clean capacity-change evidence, or FRR transfer.

## Training recommendation and application scope

ResGatedGCN is the development candidate for absolute delay, GraphTransformer for variance, and the configured-load baseline remains the MAE reference for loss. The two-seed progression gate passed at every shared tier. The single completed Tier 5 is mixed. For seed 20261212, GraphTransformer improved delay from 0.01912 to 0.01856 and variance from 0.00399 to 0.00362, while its loss MAE rose from 0.000341 to 0.000377. Completing only the second seed’s Tier 5 is scientifically justified if approved because it would resolve the missing matched comparison. The durable cursor requires approximately 9,240 archive visits to reach that boundary. Decide on Tier 6 from the original shared gate and paired and tail evidence. No training decision or selection freeze was issued by this milestone.

Both seeds were imported into opt-in CPU registries. The isolated application verified seed 20261212 as a consistent four-architecture comparison. The 25-router case returned 600/600 flows in 324 ms warm median and the 50-router case returned 2,450/2,450 in 1,934 ms warm median. Single-flow requests took 35 and 31 ms respectively. Network and per-flow values matched within `10⁻⁶` absolute tolerance for the checked flow, and the API rejected a capacity outside the fitted range. The isolated backend peaked at about 416 MiB of working set. The app shows seed, tier, epoch, checkpoint identity and limits. Its curated-configuration, load and six-hop checks are provisional eligibility safeguards. Compatible measured capacity changes, qualified uncertainty, longer-route error, port and queue outputs and receiver goodput remain open.

## Evaluation controls and isolation record

The current evaluator requires an explicitly approved freeze before it opens reserved labels. The record binds the locked protocol hash, approved training decision, common tiers, both summaries, both progress checkpoints and the eight selected inference artifacts. The independent command then uses separate calibration and evaluation archives plus the fixed official validation stress cohort. The labelled-test path requires a second, separately scoped freeze binding the independent receipt, a frozen labelled-test cohort manifest, and the per-target model choices. `--verify-only` checks the authorization and hashes without opening archives. Test scoring streams features archive by archive. The official route was verified on synthetic fixtures. Final cohort qualification still requires approval, an agreed cohort manifest and a real run. Archived Kaggle notebook versions may contain the earlier evaluator. Use the current gated evaluator for the next independent run.

**Isolation incident.** The first backend regression run invoked an existing feature-parity test that read the `simulationResults.txt` member of reserved evaluation archive `25/results_25_400-2000_19575_19599.tar.gz` and parsed row 2 to construct its eligibility mask. The test checked feature identity and emitted no predictions, metrics or label values. The development replay and app benchmark did not use that archive. The test now uses an approved selection archive, and the subsequent full regression passed. Keep this access in the independence record. When approving the independent protocol, decide how to report a sensitivity analysis for that archive. The locked archive list has been preserved. The official labelled test and the separate calibration cohort were not opened.

## Reproduction

```powershell
$env:PYTHONPATH = 'backend'
$bundle = 'data/processed/kaggle-final-export/impacttwin-train-private-export'
$root = 'data/processed/gnnet-validation-20261213'
.\.venv\Scripts\python.exe scripts/prepare_gnnet_kaggle.py restore --source $bundle --out "$root/restored"
.\.venv\Scripts\python.exe scripts/validate_gnnet_readiness.py --source $bundle --restored "$root/restored" --out "$root/selection"
.\.venv\Scripts\python.exe scripts/plot_gnnet_readiness.py "$root/selection"
.\.venv\Scripts\python.exe scripts/prepare_gnnet_kaggle.py import-models --source $bundle --out "$root/registry-seed-20261212" --seed 20261212
```

Use new output directories when reproducing these commands. The CPU evaluation took 20.12 s and peaked at about 430 MiB. Results are in `selection-evaluation.json`, `selection-diagnostics.svg` and `api-benchmark.json` under the run directory. The approval schema is enforced by `require_freeze` in [the evaluator](../../../scripts/evaluate_gnnet_comparison.py). For independent preflight, pass `--plan docs/experiments/gnnet-campaign/final-protocol.json.gz --run <restored-dir> --freeze <approved-freeze.json> --verify-only`. For official test preflight, also pass `--test-manifest <approved-labelled-test-manifest.json.gz>` and use a separately approved `official_labelled_test` freeze.
