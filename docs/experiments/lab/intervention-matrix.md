# Link, bandwidth and traffic interventions

The local runner uses one journal, lease, topology and recovery contract for OSPF cost changes, sham controls, the redundant R1–R2 link failure, bandwidth shaping, traffic variation, and combined bandwidth and traffic. Only R1 eth1 and the peer R2 eth1 are eligible for link changes. Shaping applies only to R1 eth1, requires the original `noqueue` root, reserves handle `42:` and leaves unrelated qdiscs untouched. Readback verifies the TBF rate. The runner verifies independent route expectations on all 20 directed loopback pairs and checks neighbor identities and admin state twice before measuring. After restoration it also checks all 20 directed loopback probes.

The failure trial brought both ends of R1–R2 down, removed two directed OSPF neighbor entries and moved R1→R5 from two equal-cost choices to R3 only at metric 30. Restoration recovered both next hops and all 12 Full neighbor entries. All phases recorded route and cost evidence, including the link-down state. [Link and sham receipt](link-failure.json.gz)

Bandwidth tests apply a 2 Mb/s directed TBF cap with 16 KiB burst and 100 ms configured latency limit. A short UDP probe sends 1,000-byte payloads for up to two seconds through the direct R1→R2 link. The receiver counts unique sequence-tagged datagrams within its own approximately three-second monotonic window. Goodput is receiver payload bits divided by that window. The sender offer is a configured target for its two-second send window, so equal numbers are not expected even with zero lost datagrams. On the fixed-offer trial, the cap lowered measured goodput from 5.331 to 1.423 Mb/s, with 1,466 of 2,000 sent datagrams missing and 1,466 observed qdisc drops. Restoration returned to 5.331 Mb/s and zero observed qdisc drops. No extra runtime dependency was installed. [Token bucket filter manual](https://man7.org/linux/man-pages/man8/tc-tbf.8.html)

| Trial | Baseline / intervention / restored receiver goodput (Mb/s) | Intervention receiver / sent datagrams | Intervention qdisc drops |
|---|---:|---:|---:|
| Fixed 8 Mb/s offer, add cap | 5.331 / 1.423 / 5.331 | 534 / 2,000 | 1,466 |
| Raise unshaped offer from 1 to 8 Mb/s | .666 / 5.330 / .666 | 2,000 / 2,000 | 0 |
| Raise offer and add cap together | .666 / 1.424 / .666 | 534 / 2,000 | 1,466 |

All six trials, including two shams, restored the verified baseline. All 180 phased ICMP replies were received. All 20 calculated routes agreed with the FRR installed metric and next-hop sets in each of 18 phase snapshots. The link and traffic journals took 181.15 and 302.33 s respectively, excluding preflight. The link trial overlapped the prior bounded CPU fit and its RTT values should only be treated as descriptive. [Traffic and shaping receipt](traffic-trials.json.gz)

The R1→R5 ICMP routing probe runs separately from the direct R1→R2 UDP probe. Queue drops and overlimits are interface-local counter deltas over the UDP measurement, and may include control traffic. They do not establish path-wide congestion attribution, time-series occupancy or delivery effects for other traffic. Overlimits are shaping events and do not count as packet drops. These are single bounded trials per new condition and cannot establish general efficacy or calibration on real networks.

From the repository root with the verified Debian lab running:

```powershell
.\.venv\Scripts\python.exe scripts/run_lab_cost_trials.py --distro Debian --out data/processed/lab/link-failure.json --repetitions 1 --packets 10 --mode link_failure
.\.venv\Scripts\python.exe scripts/run_lab_cost_trials.py --distro Debian --out data/processed/lab/traffic-trials.json --repetitions 1 --packets 10 --mode bandwidth_change --mode traffic_change --mode bandwidth_and_traffic
```

Each matrix also runs a no-change routing sham. Existing evidence files are preserved. Use the original filename for recovery with `--recover`. The Digital twin reads `/api/lab/trials` to display the interventions together and keeps HTTP mutation disabled.
