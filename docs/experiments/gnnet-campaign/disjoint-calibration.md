# Disjoint GNNet development inference and interval check

Freeze the checkpoint paths before this development diagnostic. The selected low-error snapshots are GraphSAGE delay stage 2 and ChebNet variance stage 0. The latest completed wider snapshots at inspection were GraphSAGE stage 3 and ChebNet stage 1. The calibration and evaluation partitions had 18 disjoint official validation archives each, split before fitting residual intervals. Both exclude the previous 966-path benchmark and the separate load-loss validation archives. The evaluation sampled 432 paths. Official labelled test stayed closed.

For each target, compute maximum absolute error per calibration archive. Use the finite-sample 90% residual quantile to obtain a symmetric radius in raw simulator target units. Report the proportion of evaluation archives for which all sampled paths fell within the interval. This broad pooled check assumes comparable archives and has only 18 evaluation clusters. It does not certify coverage for any specific congestion or topology subgroup, and it does not calibrate millisecond lab RTT.

| Candidates | Delay MAE | Delay radius / archive coverage | Variance MAE | Variance radius / archive coverage |
|---|---:|---:|---:|---:|
| Earlier selected | .06135 | .63438 / 18 of 18 | .02107 | .25223 / 16 of 18 |
| Latest completed wider | .06495 | .58235 / 18 of 18 | .02394 | .27053 / 17 of 18 |

The wider snapshots increased point errors on these archives. Preserve the earlier candidates. The broad intervals and the five-router lab's domain shift require lab abstention. The UI exposes the measured simulator coverage separately and does not issue a lab point prediction or interval. [Selected receipt](disjoint-calibration.json) · [Wider receipt](latest-disjoint-calibration.json)

```powershell
.\.venv\Scripts\python.exe scripts/calibrate_gnnet_development.py --delay data/processed/quality-460bbdf/stage-2-GraphSAGE-delay.pt --variance data/processed/variance-chebnet-20261213/stage-0-ChebNet-delay_variance.pt --out data/processed/gnnet-disjoint-calibration.json
.\.venv\Scripts\python.exe scripts/calibrate_gnnet_development.py --delay data/processed/quality-460bbdf/stage-3-GraphSAGE-delay.pt --variance data/processed/variance-chebnet-20261213/stage-1-ChebNet-delay_variance.pt --out data/processed/gnnet-latest-calibration.json
```
