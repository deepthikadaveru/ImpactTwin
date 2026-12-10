# Containerlab and FRRouting readiness

The versioned Studio bundle has passed a generated three-router startup and cleanup check in a separate management network. The five-router lab remained operational. Dynamic intervention and browser execution have separate acceptance gates. [Generated lab smoke test](experiments/lab/studio-generated-smoke.md)

Read-only assessment on 2026-12-09. Deployment was blocked by the local runtime and a missing per-node configuration binding at assessment time. See the subsequent repository-only update below.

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

## Repository-only update (2026-12-10)

The topology now maps each router's existing configuration to `/etc/frr/frr.conf` using an explicit topology-relative, read-only bind. The five source configurations were inspected for matching hostnames and router IDs; the six link definitions are unchanged. This is a proposed startup fix, not runtime evidence. The pinned image's startup behavior and permissions (including compatibility with a read-only bind) must be checked locally. If startup requires a writable integrated configuration, use an isolated per-node working copy rather than granting write access to the tracked baseline. Do not use `write memory` against the tracked baseline.

Before deployment, inspect active training processes and available RAM; preserve checkpoints and avoid competing heavy workloads. Obtain required permission for local runtime installation or system changes. In the approved Linux environment verify Docker and Containerlab versions, build the existing image from `lab/frr`, then deploy `lab/topology.clab.yml`. Check all five effective configurations, daemon status, six intended adjacencies (both directions), installed routes and loopback reachability. Do not enable campaign mutation until these checks and restoration evidence pass. See [product design](PRODUCT_DESIGN.md) for the subsequent application slice.

References: [Containerlab node binds](https://containerlab.dev/manual/nodes/#binds), [FRR integrated configuration](https://docs.frrouting.org/en/stable-10.2/basic.html#integrated-config-file). No runtime commands, tests, installations or training were executed by browser ChatGPT for this update.

## Native Docker and registry correction (2026-12-10)

User terminal confirms Debian 13.5, systemd and native Docker Engine 29.10.1 with successful hello-world. The first FRR build failed because the Docker Hub tag was not found. The Dockerfile now uses the official Quay registry, retaining 10.2.1. See https://frrouting.org/release/ and https://frrouting.org/release/10.2.1/. Verify the pull, record the image digest, rebuild and check the Containerlab version before deployment. No runtime success is claimed for this correction.

## Operational baseline (2026-12-10)

User terminal evidence: Containerlab 0.83.0; FRR 10.2.1 image built; five running containers; 12 Full neighbor entries; all five effective configurations inspected; R1 to R5 installed ECMP via 10.0.12.2 and 10.0.13.2 (metric 30). Five-packet R1→R5 probe returned 5/5 with RTT min/avg/max .083/.170/.318 ms. All 20 directed loopback ping commands succeeded; per-pair loss was not recorded. Adding vtysh.conf inside the containers removed both warnings on the observed R1 show running-config. The permanent image and passive-loopback syntax cleanup is pending a clean rebuild and deployment check. Do not conflate current live container state with the new committed configuration. Controlled change, restored routes, repeated measurements and application integration remain pending.

## First intervention (2026-12-10)

User terminal confirmed the first R1 eth1 cost 10→50→10 trial: R1's installed OSPF next hops to R5 changed from two to one (via R3) and returned to both; metric 30 throughout. Three 30-packet ICMP probes returned 90/90 total, reported average RTT .174/.161/.142 ms. [Transcribed per-packet receipt](experiments/lab/first-cost-change.json). This matches the manually calculated routing expectation, not an executed API or GNN prediction. No causal RTT improvement, full-network restoration, interface cost readback, convergence timing, or model accuracy established.

## Rebuilt and automated verification (2026-12-10)

Native Docker 29.10.1 in Debian used the local Unix socket. A clean `docker build --no-cache --pull=false -t impacttwin/frr:1.0 /mnt/d/ImpactTwin/lab/frr` and `containerlab redeploy --topo /mnt/d/ImpactTwin/lab/topology.clab.yml --timeout 90s` rebuilt and redeployed the five-router lab. All containers used image `sha256:cee1ac55b74d3f328d7d6c66832fe74530a823a301cad4b902790dd400af898e`. All five running configs showed the intended hostname, OSPF router ID and one passive loopback without warnings in the captured command output. The runner confirmed 12 Full entries, 20 installed directed loopback routes and all 20 loopback probes before the interventions.

Windows API startup can opt in with `LAB_WSL_DISTRO=Debian`. It invokes the native Docker CLI through local WSL as root and pins the Unix socket. Use it only for a trusted, local loopback API process. The native socket remains `0660 root:docker` and no TCP socket is exposed. The application only reads lab status and collected evidence. Run mutation through the explicitly invoked local CLI. [Automated experiment commands and evidence](experiments/lab/automated-cost-sham.md)
