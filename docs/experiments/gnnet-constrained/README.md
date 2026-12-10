# Constrained sampling and full-scenario training gates

## Frozen development data

The original 252-path benchmark remains the checkpoint-selection cohort. The expanded benchmark uses 36 different official validation archives across all three settings and three size bands. Three stable scenarios per archive give 108 separate scenario records with shared topology and archive effects. Its 648-path core draws six eligible paths uniformly per scenario. Nonduplicated stress additions target routes exceeding six hops, configured load at least capacity, and graphs with at least 200 nodes. The combined manifest contains 966 paths, including 597 over six hops, 82 at or above capacity and 376 on graphs with at least 200 nodes. Stress groups overlap. Score the core as the primary comparison and describe combined/stress scores under their sampling design. Bootstrap scenarios as clusters and check sensitivity to clustering by archive or topology.

Rebuild with `.\.venv\Scripts\python.exe scripts/build_gnnet_development.py --out <fresh-development.json.gz>`. The [frozen manifest](development.json.gz) stores path IDs, slice memberships and the expanded record fingerprint `af90c361f23542a0ea9410c2aa3e3c5de33ddf82d2f04f2b492db6e5718cae51`. `scripts/train_gnn.py --development-selection <manifest>` checks both validation fingerprints and keeps expanded validation separate from fitting and checkpoint selection.

**GNNet train support:** the complete local training census contains routes of 1–6 hops, graphs of 25–50 nodes, Poisson arrivals and binomial packet size with configured mean 1,000. Greater hop counts and other conditions outside this domain require explicit reporting, support checks, and possible abstention in the product. Expanded simulator development scores cannot validate transfer to FRR.

## Matched experiment protocol

1. Start at the measured 4,896-path tier. Use path-uniform draws as the reference. For the constrained arm, reserve one unique observed path per topology–routing pair, allocate at least two paths per joint cell below 0.1% prevalence where available, and reserve at least the ceiling of its population-proportional count for load ≥1. Allocate remaining slots closest to population cell proportions. The exact selector streams the population, excludes reserved paths from residual draws, and rejects mismatched cell totals or infeasible floors. Preserve the first-tier IDs as reservations when adding larger nested tiers.
2. Match path budget, checkpoint benchmark, features, optimizer, architecture settings and initialization/order seeds. Use paired sampling seeds, initially 20261209 and 20261213, and repeat finalist configurations with at least three independent initialization seeds. Keep the established maximum eight epochs, minimum four, patience three and validation-MSE improvement threshold 0.000001 for the initial comparison. Record best and last epoch and usable resume state.
3. Report core MAE/RMSE, p95 absolute error, worst supported group MAE, per-scenario error, size, setting, >6 hops, and load ≥1. Report all slice counts and require at least three scenarios for worst-group ranking. Measure loader throughput, optimizer throughput, wall/process CPU, peak working set, disk and inference time.
4. For this development comparison, require constrained core MAE, core RMSE and core p95 absolute error within 5% of uniform on both paired seeds, plus at least a 5% reduction in the worst supported stress-slice MAE on both seeds. Reject adoption if any supported long/load/large stress slice worsens by more than 5% or the constrained arm exceeds an eight-minute or 1.5 GiB per-process gate. These are pilot comparison margins and have no established lab meaning. If neither method clears the stability and cost gates, report the trade-off and keep both experimental comparators.

## First matched coverage result

Ran `.\.venv\Scripts\python.exe scripts/sample_gnnet_constrained.py --seed 20261209 --budget 4896 --workers 4 --max-wall-seconds 900 --out docs/experiments/gnnet-constrained/seed-20261209.json.gz`. The exact rank scan reconciled every residual cell count with the census, checked uniqueness and produced the [matched manifest](seed-20261209.json.gz). The uniform arm's path IDs exactly matched the earlier audited random draw, so its coverage figures are taken from that evidence.

| Metric | Uniform | Constrained |
| --- | ---: | ---: |
| Paths | 4,896 | 4,896 |
| Scenarios | 4,780 | 4,776 |
| Topology–routing pairs | 408 | 408 |
| Joint cells (out of 112) | 98 | 112 |
| Rare joint cells (out of 41) | 27 | 41 |
| Paths at configured load ≥1 | 90 | 108 |
| Joint total variation from census | .04369 | .00589 |

The constrained load floor was 97, and all rare-cell minima were met. This establishes a coverage improvement for one sampling seed. Adoption still requires paired learning and stress-error results.

The [CPU profile](cpu-profile.json) measured a 96-path prepared workload across all six train sizes. In three short GraphTransformer passes per setting, changing the update quota from one path to eight cut median step-loop elapsed time from 0.784 to 0.577 s, with 96 versus 12 optimizer updates. This changes optimization and has not been evaluated for learning equivalence. The four one-path step timings, extrapolated linearly from 88 timed paths per model, put four epochs at roughly 493 s for 4,896 paths before I/O, validation and baselines. This is a projection from a profile run alongside the scanner, not a production runtime. It does not clear the eight-minute launch gate. Profile archive-local loading, recertify the wall budget in isolation, and verify real checkpoint continuation before expensive matched fits.

## Scale and sufficiency

Target all 120,000 train scenarios through archive-local batches. Use the deterministic eligible-ordinal rotation as an exposure baseline and compare it with within-scenario stratified rotation for long and high-load paths. Report actual distinct scenarios, distinct paths, graph–route coverage and cell occupancy after every pass. The affine path schedule visits every ordinal before repetition; it is configuration-blind within a scenario. The scheduler measurement excludes archive decoding, tensor construction and optimizer steps.

Use 16K, 65K and 262K as measured learning-curve checkpoints, with one million and larger exposure tiers when feasible. Path counts are not adequacy thresholds. A 65K-path cohort cannot include all 120K scenarios even with one path per scenario. Eight paths per scenario yield 960,000 selections per full pass. Track exposure and optimizer updates separately, especially when batch size changes.

Profile loader versus optimizer cost. Reuse adjacency/route operators per topology, decode archive-local groups once, and size bounded prefetch queues before increasing workers. Compare batched forward and gradient behavior against individual graphs; record effective batch size and learning rate because gradient accumulation changes the update schedule. Before long jobs, verify interrupted versus uninterrupted replay with a checkpoint containing model, optimizer, scaler, RNG state, manifest fingerprint and the epoch/batch cursor. Only the deterministic schedule cursor exists so far.

Final model selection requires measured scenario and structural support, rare-cell coverage, saturation across successive evaluated tiers, multi-seed stability, acceptable tail and worst-group errors, and a frozen protocol before independent official held-out evaluation. Keep final test labels isolated. Free Colab is a possible bounded accelerator check after resume works; GPU availability, limits and VM lifetimes vary. No hosted GPU was run or benchmarked. [Colab resource limits](https://research.google.com/colaboratory/faq.html#resource-limits)
