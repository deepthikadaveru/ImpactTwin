# Product design and first integrated workspace

## Guided GNNet workspace (2026-12-12)

Open **Network Studio** and choose **Find a bottleneck**. Pick the endpoints of a flow in the lists or on the topology. The blue marker advances one router at a time along the archived route. Pause, step backward or restart to inspect how much capacity each next connection has and how many other flows share it. Playback speed controls the illustration.

Use **Plan a change** with a GNNet example open to reach that example's connection inspector. **Inspect peak load** selects the direction carrying the highest offered load relative to its capacity. Change the capacity, then compare the two calculated load ratios against the 100% line. Keep named alternatives during the session or export them together with the revision, results and checkpoint hashes.

**Advanced** links the traffic and directed topology reachability matrices to the same route selection. Its resilience view reports mutually reachable groups, physical bridges and articulation routers. **Research** exposes the archive and distinguishes configuration calculations, provisional checkpoint estimates and attached measurements. Each mode keeps the current project, route and comparison in memory.

Network forecasts are opt-in and produced in 24-flow batches over active paths of at most six hops. Matching archived configurations and capacity and load gates restrict admissible proposals. Network means give each supported flow equal weight. Review the four architectures separately and inspect the largest estimated changes by flow. Qualified uncertainty, compatible GNNet laboratory measurements and operational acceptance remain pending.

Explicit playback and stepping take inspiration from the trace controls in [Cisco Packet Tracer Simulation Mode](https://tutorials.ptnetacad.net/help/default/mode_simulation.htm). The [beginner-first brief](UX_ACCEPTANCE_SPECIFICATION.md) records the broader acceptance criteria.

## Network Studio (2026-12-10)

The default workspace opens the verified example. The project explorer offers a blank design, templates and an import. Users edit on the canvas or in the inspector, compare a selected route with a saved revision, then save or export the comparison. A route that loses reachability and declared traffic at or above configured capacity receive evidence-based explanations. The example links to the existing administrator planner and its matching laboratory recordings. Read the [architecture audit and acceptance matrix](NETWORK_STUDIO_ROADMAP.md).

**Prepare for lab validation** checks a saved revision and explains missing addresses, incompatible interfaces or unsupported topology size. Eligible designs can export a checksummed bundle. The panel communicates expected neighbor count and separates preparation from runtime verification. [Generated lab smoke test](experiments/lab/studio-generated-smoke.md)

## Administrator workflow (2026-12-10)

**Plan a change** shows the saved five-router FRR configuration. Use it to review an outgoing OSPF cost, simulate a two-direction link failure, or propose a directional bandwidth cap with declared traffic. A revision fingerprint prevents comparing a proposal against a changed saved baseline. Unknown physical capacities remain unknown.

The impact review answers who loses connectivity, who loses a next-hop choice, and where declared traffic exceeds a configured cap. Current and proposed topologies share fixed positions. Inspect individual source/destination routes or open the full routing table only when needed. Alternatives calculate a keep-current option and, when applicable, a smaller change or a cap at the declared offer. Performance estimates abstain in the five-router lab domain. An OSPF metric is a routing weight and is never displayed as delay.

Verified Lab evidence is a separate workspace with a return path to the unchanged proposal. The planner matches recordings to the change type, interface, configuration and calculated all-pair paths. It does not attach RTT for an unmeasured route or associate a combined-traffic measurement with a fixed-offer proposal. A clean setup can review the checked-in recordings with archive provenance and no live lab. A supported proposal can prepare the bounded local validation command. The browser does not apply configuration changes. Research & audit keeps simulator evidence, checkpoint coverage and machine-readable exports behind secondary navigation and disclosures.

The real-browser acceptance walkthrough covers a first visit, proposal, computed path impact, an alternative, a matching trial, an unsupported evidence match, keyboard use, and a small viewport. It has not been run with an independent administrator. See the previous sections for technical references and tool availability.

Product owner direction, 2026-12-10. Functionality and reliable evidence outrank visual polish. This is a design specification, not an implemented or reviewed UI.

## First vertical slice
- Display the actual five-router lab, its readiness, and baseline/proposed configurations; compare supported routes, reachability and offered loads through the existing API.
- Present affected links and flows with clear before/after legends, including indirect effects once implemented. Unknown ECMP loads must remain unknown.
- Keep deterministic configured results, simulator predictions and observed lab measurements distinct. Show units, checkpoint identity, domain warnings, uncertainty when validated, and unavailable states. Never turn an unavailable metric into zero or invent a confidence percentage.
- Provide a deliberate change review, execution status, observation evidence and verified restoration. Live mutation remains blocked until the lab safety gate is met.
- Keep the model interface modular so retraining can replace versioned predictors without rebuilding the UI.

## Visual and usability requirements
Use a coherent, restrained enterprise network-operations visual language: readable topology canvas, compact inspector, clear change diff, accessible status semantics, comparison plots with explicit axes and units, keyboard navigation, responsive layout, and purposeful loading/empty/error states. Do not use color alone for status. No fabricated metrics, decorative charts or unnecessary animations.

Inspect local availability and instructions for Taste Skill, Web Design Guidelines, Awesome Design, Image to Code and Playwright CLI. Use applicable installed tools, do not assume they exist or pay to obtain them. Use references as inspiration, not copied proprietary interfaces. Use Playwright on the actual rendered application for screenshots, keyboard and responsive checks, and end-to-end workflows using actual backend responses or explicitly labelled fixtures. Record real test outcomes.

## Acceptance sequence
1. Runtime and routing agreement; safe measured change and restoration.
2. Functional integration, provenance and unsupported-condition handling.
3. Usable change review and before/after views with real values.
4. Visual refinement and responsive/accessibility verification.
Do not make deployment or accuracy claims based on a polished mockup. See [requirements](REQUIREMENTS_TRACEABILITY.md) and [lab readiness](LAB_READINESS.md).

## Verified change-review slice (2026-12-10)

The Digital twin workspace now shows a fixed-position topology for the five-router lab, with keyboard-selectable directed routes, trial and phase controls, changed-link and node cues, and a route evidence inspector. It charts the actual individual ICMP replies on a shared scale and explains the loss of next-hop choice. Predictions, congestion telemetry and confidence are explicitly unavailable for these trials. Previewing other proposed network configurations and starting trials from the UI are future integrations. Nautobot's intended-state and verification workflow informed the inspector hierarchy. [Nautobot capabilities](https://networktocode.com/nautobot/)

Taste Skill, Web Design Guidelines, Awesome Design and Image to Code were not installed in the checked local skills catalogs. The Playwright Test CLI was run locally with a temporary test dependency and installed Chrome after reviewing its command instructions. The rendered app passed two browser tests, including desktop and 390 px mobile, keyboard phase activation, a different directed route, and labelled empty and request-failure cases. Screenshots are in local `data/processed/lab/playwright-final`. [Playwright CLI manual](https://playwright.dev/docs/test-cli)

```powershell
Set-Location frontend
npm install --no-save --no-audit --no-fund --package-lock=false @playwright/test
npx --no-install playwright test tests/change-workspace.spec.ts --workers=1 --output=../data/processed/lab/playwright-final --reporter=line
```

The unified journal extends the same controls to redundant-link failure, directed bandwidth shaping, traffic and combined bandwidth/traffic trials. The map marks an administrative failure and local observed qdisc drops separately. The receiver panel pairs sender offer and verified shaping limit with observed payload rate, data loss and local queue counters. GNNet simulator validation is expandable and separated from the explicitly abstained live prediction. [Intervention methods](experiments/lab/intervention-matrix.md)
