# Automated R1 cost change and sham comparison

From clean branch base `361900f`, the collector ran the serialized, allow-listed R1 eth1 cost action and alternating sham controls on the rebuilt lab. The [compressed evidence](automated-cost-sham.json.gz) contains all individual ICMP RTTs, calculated next-hop expectations, observed installed OSPF routes, cost readback, Full neighbor identities and restoration checks. The original [manual receipt](first-cost-change.json) remains independent evidence.

| Repetition and action | Baseline RTT (ms) | Intervention RTT (ms) | Restored RTT (ms) | Measured replies |
|---|---:|---:|---:|---:|
| 1, sham | .17695 | .15290 | .13060 | 60/60 |
| 1, cost change | .17550 | .13200 | .11000 | 60/60 |
| 2, cost change | .13915 | .16590 | .15995 | 60/60 |
| 2, sham | .12720 | .11435 | .12095 | 60/60 |

Both cost trials moved R1→R5 from two next hops to R3 only and restored both next hops at metric 30. The shams retained both next hops. Calculated and installed route metrics and active next-hop sets agreed for all 20 directed loopback routes in all 12 sampled phase snapshots. Each restoration also passed 20 directed loopback probes. The 240/240 count covers the phased R1→R5 probes only. The loss observation is specific to these tests. RTT moved in opposite directions across the two cost trials, and the shams moved too. This supports the routing mechanism without demonstrating a latency benefit or validating simulator predictions. The 249.30 s capture interval excludes the initial readiness checks. Per-phase polling elapsed includes two full-network snapshots and command overhead; it is not a measurement of exact OSPF convergence time.

From the repository root, after deploying the lab:

```powershell
.\.venv\Scripts\python.exe scripts/run_lab_cost_trials.py --distro Debian --out data/processed/lab/cost-trials.json --repetitions 2 --packets 20
```

An existing report is preserved. Use another JSON name in the local lab directory for new runs. For a report marked `restoration_pending`, pass the same path and `--recover`. The recovery command restores cost 10 and checks routing and reachability before clearing the marker. Recovery was exercised via a forced measurement failure in tests, and ordinary restoration passed four live trials. Direct HTTP mutation stays disabled. Automatic link failures, bandwidth/traffic shaping, and receiver goodput need distinct intervention and restoration contracts before lab runs.

Set `LAB_WSL_DISTRO=Debian` in the trusted loopback API process and open **Digital twin**. The workspace reads the local `cost-trials.json` evidence and supports trial, phase and route selection. Switch to the cost intervention and then to Restored to see the route change. The UI keeps calculated and installed routes, measured ICMP RTT and unavailable performance predictions separate.
