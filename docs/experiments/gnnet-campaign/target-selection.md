# Per-target selection and wider-cohort follow-up

## What changed at the wider tier

After three 66,600-path passes, development core MAE for delay was .074048, .062653 and .081534 against the previous selected .058009. Its online loss fell from .08512 to .07941 over the same passes. Variance MAE was .032365, .026585 and .029329 against .024008 previously. Only the second wider pass cleared the provisional variance gate. The stage starts from the previous selected weights but resets AdamW moments and its LR schedule. A falling training loss with oscillating validation error argues against simply adding epochs.

The [controlled replay](widening-ablation.json) loads each earlier selected checkpoint, uses one 1,800-path pass on six old archives or six new archives and varies LR by a factor of 10. The replay and new samples had 29 and 38 high-load paths. At LR .003, core delay MAE was .065888 on replay and .055688 on new archives. Variance had the opposite response, .020110 on replay and .025835 on new archives. At LR .0003, results stayed closer to the starting checkpoints. This demonstrates sensitivity to both newly sampled data and the size of the update. The small ablation does not quantify architecture limits or prove that either LR is globally better.

The existing standalone run reached its 540 s cap after 340,800 distinct paths from 5,550 scenarios and all 408 topology–routing pairs. It used 541.82 s elapsed, 522.73 CPU s and 517,971,968 bytes peak working set, including validation. The checkpoint cursor was epoch 3, archive 80, both zero-indexed. A separate supervisor waited for that process and resumed the same settings and checkpoint. Its first additional slice reached 420,900 distinct paths. It can resume one more wall-clock pause and stops on quality or other resource limits. All prior tier checkpoints remain in the run directory. [Continuation receipt](continuation-receipt.json)

The second resume finished quota 37 with 450,000 distinct paths from 5,550 scenarios. Both selected checkpoints came from epoch 4. Delay finished at .063033 MAE and .221976 p95, behind the earlier .058009 MAE checkpoint. Variance reached .022434 MAE and .091859 p95, improving on the earlier .024008 MAE. Both cleared the stronger baseline gate and began quota 146, which will add new scenarios as the archive prefix widens. The earlier delay checkpoint remains available for direct comparison.

## Matched selection protocol

Use four optimization passes with identical fixed official-train paths for GraphSAGE, ChebNet, ResGatedGCN, GraphTransformer and the reference RouteGRU, independently for delay and variance. Compare each with the forest and constants fitted on those exact paths. The two runs each use a different sampling seed, the same Torch seed, 18 train archives across six topology sizes and 5,400 unique paths. Keep the 966-path development benchmark fixed. Select checkpoints using core error and stress performance, then check whether the architecture's ranking and progression gate survive the cohort change. The initial screen cannot establish training sufficiency or justify eliminating an architecture based on runtime alone.

The two completed runs shared zero train archives. Each fit used 450 scenarios and 21,600 path presentations over four passes. The [selection summary](matched-selection.json) and [seed 13](matched-20261213.json.gz) and [seed 17](matched-20261217.json.gz) curves retain exact archives, learned metrics, cohort-specific forest scores, p95, bias and stress decisions.

| Architecture | Delay core MAE, mean ± sample SD | Cleared both cohorts | Variance core MAE, mean ± sample SD | Cleared both cohorts |
|---|---:|:---:|---:|:---:|
| GraphSAGE | .06248 ± .01592 | Yes | .02552 ± .00426 | No |
| ChebNet | .06519 ± .00673 | Yes | .02294 ± .00127 | Yes |
| ResGatedGCN | .09443 ± .00756 | Yes | .02344 ± .00453 | No |
| GraphTransformer | .12642 ± .03820 | No | .02488 ± .00258 | No |
| RouteGRU | .07221 ± .00179 | Yes | .02258 ± .00035 | No |

ChebNet was the only variance candidate to clear the original and stronger forest gates on both cohorts. RouteGRU had slightly lower average variance MAE but failed the high-load forest gate on seed 13. ChebNet resumed the seed-13 selected checkpoint in a separate nested run, completed quota 9 with 70,200 distinct paths from 1,350 scenarios and advanced to quota 37. Its selected epoch 3 reached .018915 variance MAE and .095225 p95. The warm-started run spent 232.12 s elapsed and 222.92 CPU s through this tier, with 512,450,560 bytes peak working set. ChebNet and RouteGRU remain relevant delay challengers given their stability. The matched screen took 433.16 and 429.68 s wall, 411.55 and 409.47 CPU s, and 558.4 and 558.5 MB peak process working set. Run files were 1.77 and 1.69 MB before each final report.

## Loss and directed-port contracts

The learned loss reference interpolates a monotonic curve over configured maximum directed path offered load divided by capacity. Its inputs come from configuration. It reports an unavailable estimate outside observed load support or in a load band with fewer than 20 fitted paths. Network-size and route-length shifts get their own warnings. Those warnings matter because virtually all official validation sizes are outside 25–50 train nodes. A point prediction under a structural warning remains exploratory. Calibrated coverage and lab transfer are separate acceptance requirements.

The [disjoint loss benchmark](loss-disjoint-development.json) evaluated 389,067 paths in 18 official development scenarios whose archives were excluded from the 966-path benchmark. The two curves issued 385,870 and 387,898 estimates. Overall MAE on issued paths was .002277 and .002440. For load at or above capacity it was .015113 and .015901, versus .017457 and .017746 for the idealized capacity-only loss formula on the same issued rows. The p95 absolute error at capacity was .05237 and .05445. Both curves flagged all 389,067 paths for unseen network size and 137,919 for unseen hop count. No estimates were issued for the 3,197 and 1,169 paths outside the fitted load ranges. MAE and coverage on this sample support keeping the curve as the leading GNNet loss candidate. High-load tails and structural extrapolation still preclude an operational SLA claim.

The [directed-port audit](ports-and-throughput.json) joined labels by directed endpoint pair and required exactly one queue per observed port. It fitted 2,184 ports in 12 training scenarios and evaluated 12,392 ports in 18 development scenarios. Clipped configured load reached .00327 port and queue utilization MAE overall and .00912 at or above capacity. The configured-load curve gave .15613 mean queue occupancy MAE overall and 1.31341 at or above capacity. The maximum occupancy curve reached 1.25587 overall and zero error on 289 high-load ports in this bounded subset. This is initial single-FIFO evidence and requires wider validation before deployment. Use archived simulator occupancy units.

The same audit checked 339,959 official development paths for bandwidth semantics. On 37,166 paths with at least 5% loss, the median absolute raw-bandwidth discrepancy relative to the generated-rate proxy was 0.57%. The discrepancy from the delivered-rate proxy was 10.97% of generated rate. Both proxies used configured mean packet size. This result supports generated traffic semantics for that raw field. Delivered application goodput requires receiver-side payload bytes over an aligned measurement interval. Exact delivered bits would need received-packet sizes or a receiver byte counter. No GNNet delivered-goodput model was fit. [GNNet 2021 dataset format](https://bnn.upc.edu/challenge/gnnet2021/dataset/)

## Acceptance thresholds before final evaluation

Use the existing promotion gates for development only. Before freezing a candidate for independent test evaluation, require either complete eligible scenario visitation with measured rare/joint group coverage, or explicit authorization for a narrower supported domain. Require reproducible comparison on independently sampled train cohorts, improvement over a fit-budget-matched strong baseline of at least 5% overall and no more than 10% degradation in p95 or any mandatory stress-group MAE. Mandatory slices include above-six-hop routes, load at or above capacity and large graphs for path outputs, and the high-load slice for directed port/queue outputs. For loss also score zero and positive labels separately and report error versus issued coverage. Report signed bias and the worst supported deployment-relevant group. Use scenario-clustered uncertainty. A plateau is insufficient if the acceptance gates still fail.

Application acceptance uses measured paired deltas in the metric's own units. Pre-register a per-metric decision margin before scoring. Use half the smallest relevant operator action threshold or service guard band, whichever is smaller. Estimate the no-change p95 absolute paired delta from repeated sham/restoration trials using the same measurement contract. Require sham noise below the margin, absolute bias no greater than half the margin, overall MAE no greater than the margin, and p95 and worst-supported-group MAE no greater than twice the margin. Require at least 90% direction agreement on changes larger than twice the margin, and mark smaller or margin-straddling SLA decisions uncertain. For nominal 90% intervals require at least 90% empirical scenario-level coverage and constrain median half-width to the decision margin. Report coverage and width together, including the lowest-support groups. Calibrate on separate scenarios. Concrete units and service margins depend on the configured SLA and compatible lab measurements and are still pending.

Apply the same rule to one-way delay, the chosen delay-variance estimator, loss fraction, directed utilization, FIFO occupancy and receiver goodput. Jitter as measured by a transport tool must be reconciled to the chosen variance estimator. Use configuration/routing algorithms for exact reachability, route and offered-load decisions. Keep simulator, lab, and deployed SLA evidence distinct. The official labelled test remains closed pending protocol freeze after full eligible validation and uncertainty evaluation.

The local lab inventory still lists only a stopped `docker-desktop` WSL2 distribution and the Docker Linux engine named pipe is absent. Compatible receiver measurements, sham noise and concrete SLA margins remain missing.

## Reproduction commands

Run from the repository root with the project virtual environment and one BLAS thread. The development cache was built by the prior campaign.

```powershell
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
foreach ($seed in 20261213,20261217) {
  .\.venv\Scripts\python.exe scripts/run_gnnet_quality_campaign.py --out "data/processed/matched-$seed" --quotas 3 --epochs 4 --matched --seconds 540 --sampling-seed $seed --development-cache data/processed/quality-development-v1.pt
}
.\.venv\Scripts\python.exe scripts/summarize_gnnet_selection.py --runs data/processed/matched-20261213/summary.json data/processed/matched-20261217/summary.json --out data/processed/matched-selection.json
.\.venv\Scripts\python.exe scripts/diagnose_gnnet_widening.py --checkpoints data/processed/quality-460bbdf --development-cache data/processed/quality-development-v1.pt --out data/processed/quality-widening-ablation.json
.\.venv\Scripts\python.exe scripts/evaluate_gnnet_load_loss.py --fits data/processed/matched-20261213/summary.json data/processed/matched-20261217/summary.json --out data/processed/loss-disjoint-scenarios-20261224.json
.\.venv\Scripts\python.exe scripts/evaluate_gnnet_ports.py --out data/processed/ports-20261217.json
.\.venv\Scripts\python.exe scripts/run_gnnet_quality_campaign.py --out data/processed/variance-chebnet-20261213 --quotas 9 37 146 556 800 --epochs 4 --sampling-seed 20261213 --seconds 540 --promote-matched data/processed/matched-20261213/progress.pt --candidate ChebNet:delay_variance --development-cache data/processed/quality-development-v1.pt
```
