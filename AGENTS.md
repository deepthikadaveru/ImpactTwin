# ImpactTwin agent instructions
Read PROJECT_CONTEXT.md, PROJECT_STATUS.md, ROADMAP.md and DECISIONS.md before changing code. If a local CLAUDE.md exists, read it too and respect its rules.
- Think before coding: state assumptions, tradeoffs, scope and success criteria. Prefer the simplest solution; clarify consequential ambiguity.
- Make surgical changes, match existing style, avoid unrelated refactors, speculative features and dependencies.
- Reproduce defects with tests, verify each change, report actual results and failures. Never fabricate metrics, experiments, references or claims.
- Local Codex is the implementation owner. Browser ChatGPT is architecture/research/review only after handover. Avoid concurrent edits.
- Work on fix/research-validity-and-data-quality. Check git status and fetch before work; preserve user changes. Do not force push, reset, delete branches, merge main or open extra PRs without approval. If divergence occurs, stop and report; never silently overwrite.
- Use D:\ImpactTwin and its .venv Python. Keep raw GNNet archives immutable; do not extract or convert the full dataset, delete files, install dependencies, launch lengthy training, or incur paid compute without approval. Never commit datasets, credentials, checkpoints or generated bulk outputs.
- At each verified milestone update PROJECT_STATUS.md with exact commands, actual results, commit/base, blockers and next action; update DECISIONS.md for substantive design changes. Commit only scoped changes; push the existing feature branch with user approval. One consolidated PR only after approval.
- Do not assume that passing fixtures proves numerical correctness or real-network transfer. Keep simulation and lab measurements distinct.
