# Status at handover (2026-12-09)
Branch fix/research-validity-and-data-quality. Last known application commits 98bf299 (optional capacity features), 8551176 (tests), preceded by 479a8ee (test correction), ef5a106 (parser), d02c858 (regression tests), 90f11fb (GNN correction), 6f6ee88 (training split/baselines). Check actual git log and working tree; do not overwrite divergent local changes.
## Verified by user's local terminal
- Original main 15 tests passed; feature branch at 479a8ee: 18 passed, one nonblocking Starlette/httpx warning, 6.46s.
- Real-data basic parser: 500 records each train, validation, test-with-labels and test. All 2000 correct route endpoints; 8 features; 1500 labels and 500 null test labels. Train 25 nodes one topology; other samples 100 nodes two topologies each. Train delay min .028985 max .416495 mean .152195054; validation min .487725 max 3.05217 mean .95763797; labelled test min .094257 max .583608 mean .257142858. First samples only, not representative. Files total 15,151,570 bytes.
- Latest VS Code screenshot shows enriched_*.jsonl files, but contents, successful conversion and 20-test result are NOT verified. Inspect local outputs instead of assuming success.
## Pending / immediate next task
1. Read handover docs and local CLAUDE.md if present. Audit git status, branch, log, Python and datasets. No code edits initially.
2. Run .venv\Scripts\python.exe -m pytest -q (expected 20, not verified).
3. Validate existing enriched files: 500 each, 18 finite features, labels/nulls, route endpoints, bottleneck and load ratios, identical basic fields vs smoke files where matching sample IDs. Re-run capped conversion only if needed: python scripts/prepare_gnnet.py --root data --split train --out data/processed/enriched_train.jsonl --max-records 500 --capacity-features (repeat other splits). Report actual errors.
4. Independently compare official DataNet reader against same raw scenarios, especially EqLambda, average packet size (distribution-dependent offsets), bandwidth units, mean delay, active flows and masks. Current parser may silently coerce malformed traffic to zero; investigate before claiming correctness. Parallel links intentionally rejected in enriched mode because routes identify nodes only. Check eight-feature code/test dimension against actual runtime if inconsistent.
5. Propose minimal corrections and benchmark storage only after numerical verification. Do not start full conversion or training.
## Not verified
Full archive coverage, test/test-with-labels scenario correspondence, official reader numerical comparison, capacity feature real-data correctness, compact storage, official-split training, accuracy, FRR deployment and change-impact prediction. No main merge or PR authorized.
