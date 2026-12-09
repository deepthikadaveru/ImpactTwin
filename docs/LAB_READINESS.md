# Containerlab and FRRouting readiness

Read-only assessment on 2026-12-09. Deployment is blocked by the local runtime and a missing per-node configuration binding.

| Check | Observed result |
| --- | --- |
| WSL runtime | `wsl --version` reported WSL 2.6.3.0 and Linux kernel 6.6.87.2. With approved host access, `wsl --list --verbose` listed only the stopped `docker-desktop` WSL2 distribution. A user Linux lab distribution was not present in that inventory. |
| Docker | Client 29.8.2 was available. `docker context ls` listed `desktop-linux`, and `docker --context desktop-linux version` could not reach its Linux-engine named pipe. Host and WSL readiness still require a reachable Linux engine. |
| Lab binaries | Windows `Get-Command containerlab,vtysh` found neither command. Containerlab availability in a user Linux environment remains unverified. |
| Storage | `Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3'` reported 57,123,598,336 free bytes on C: and 76,808,806,400 on D: at inspection. Image download and runtime usage remain unmeasured. |
| Topology and addressing | A static repository audit found five unique router IDs, 12 distinct endpoint references and six distinct paired IPv4 subnets in OSPF area 0. The daemon config enables Zebra and OSPFd. These checks validate file consistency only. |
| FRR configuration | The Dockerfile copies `r1.conf` through `r5.conf` into `/etc/frr/`. The five topology entries have no bind, startup-config, or explicit load step selecting the matching file. FRR's integrated startup path is `/etc/frr/frr.conf`. The base image tag and runtime config acceptance remain unverified. [FRR integrated configuration](https://docs.frrouting.org/en/stable-10.2/basic.html#integrated-config-file) |
| Application control | `LabAdapter` can query Docker for lab containers. The campaign implementation persists plans with live mutation blocked. It does not yet collect baseline, changed, or restored measurements. |

## First deployment checkpoint

1. Select an approved user WSL2/Linux environment and confirm one reachable Linux container engine from that environment and the API runtime. Confirm the Containerlab and FRR image versions and record the image digest. Keep the runtime local to the isolated lab. [Containerlab on Windows](https://containerlab.dev/windows/) · [FRRouting container kind](https://containerlab.dev/manual/kinds/frr/)
2. Choose explicit per-router startup configuration on the pinned image. The current `linux` kind can use distinct bindings to `/etc/frr/frr.conf`; an FRR-native migration is an alternative requiring a separate image and schema check. Verify the effective running configuration and daemon status on every node before treating the lab as ready. [Linux container kind](https://containerlab.dev/manual/kinds/linux/)
3. Confirm the six intended OSPF adjacencies and loopback reachability. Capture baseline routes, interface map, traffic pattern, and probe definition. Record ECMP where present or define unequal costs for a deterministic single-path experiment. Exercise one approved cost change, verify convergence, restore the original cost, and require the restored routes and reachability to match the baseline. Persist raw measurements and restoration evidence with provenance.
4. Wire the first application slice to show the configured change, predicted before/after value and delta, observed RTT delta, and restoration outcome. Keep GNNet simulator-delay predictions and measured lab RTT in separate fields until the measurement definition and units are reconciled. The five-router lab is also smaller than the GNNet fit graphs, so a working demo establishes the application flow while transfer accuracy remains unevaluated. Gate automation on a manually verified change-and-restoration cycle.

The readiness assessment installed no software, started no lab, and made no runtime or routing changes.
