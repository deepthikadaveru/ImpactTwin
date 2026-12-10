# Product design and first integrated workspace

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
