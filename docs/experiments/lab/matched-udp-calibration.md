# Matched UDP calibration collection

Run on 10 December 2026. Three blocks alternate a fixed-offer sham and a 2 Mb/s cap at the same configured 8 Mb/s UDP offer. Collect receiver payload goodput, datagram counts, local interface counters and qdisc deltas in each phase. Separate R1→R5 ICMP probes monitor connectivity. The sham uses the same receiver workload in all three phases without shaping. The established runner checks route parity and restores the unshaped lab before advancing.

## Commands and artifacts

Launched from `D:\ImpactTwin` using a hidden Windows process with stdout and stderr redirected next to the journal. Parent PID 5916, worker PID 58656, monitor PID 40612.

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -u scripts/run_lab_cost_trials.py --distro Debian --out data/processed/lab/calibration-udp-20261210.json --repetitions 3 --packets 10 --mode traffic_sham --mode bandwidth_change
powershell.exe -NoProfile -File scripts/watch_lab_calibration.ps1 -WorkerId 58656 -Journal data/processed/lab/calibration-udp-20261210.json -Log data/processed/lab/calibration-udp-20261210.resources.jsonl
```

Monitor the journal and matching `.stdout.log`, `.stderr.log` and `.resources.jsonl` files under `data/processed/lab`. The local logger samples Python worker resource use every ten seconds. Docker and WSL loads are outside those process statistics. If the worker exits with `restoration_pending=true`, run the same runner command with `--recover` and confirm the lab is restored. After recovery, repeat the original command with `--resume`. Completed trial slots are skipped and incomplete records are retained in `interrupted_trials`. Use the current worker PID to restart monitoring.

Earlier GNNet best snapshots are `data/processed/quality-460bbdf/stage-2-GraphSAGE-delay.pt` and `data/processed/variance-chebnet-20261213/stage-0-ChebNet-delay_variance.pt`. The wider resumable cursors are `progress.pt` in each respective directory. The official validation evidence and widening replay are preserved in [checkpoint calibration](../gnnet-campaign/disjoint-calibration.md) and [target selection](../gnnet-campaign/target-selection.md). No fit runs alongside this collection.

## Gates

Accept the collection only when all six planned trial slots have three complete phases, route and neighbor checks pass, all 20 recovery probes pass per trial, counters are nonnegative, the receiver and sender counts are valid, and the final journal has `completed_at` with restoration clear. Report matched goodput and drop changes with the sham differences. This one topology and three blocks provide initial repeatability evidence. Before claiming calibrated lab performance, pre-register operator margins and collect disjoint blocks with more settings and routes. Compare any later predictor against a simple configured-offer/capacity baseline at matched receiver-window semantics. Queue occupancy, one-way delay and official final-test evaluation remain separate requirements.
