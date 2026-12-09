# Decision log
- One implementation owner: local Codex; browser ChatGPT reviews pushed state. Same feature branch, no concurrent edits or extra PRs. Handover documentation is the shared context, not automatic chat synchronization.
- Preserve GNNet official partitions; test labels never train or tune. Existing grouped split code is not yet official-split implementation.
- Use explicit route endpoint keys rather than indexing route lines as n²; preserve graph direction and reject malformed alignment.
- Basic eight features retained; optional capacity mode adds ten: incoming/outgoing degree, capacity, offered load, max outgoing ratio, bottleneck capacity, max path ratio, route position. Calculate scenario load once. EqLambda/capacity compatibility is a hypothesis requiring independent reader verification before scientific claims.
- Avoid arbitrary allocation of traffic to parallel links; fail explicitly until routing semantics verified.
- Raw data immutable; avoid full path-level JSONL. 2 GiB cache is a proposed budget, not measured requirement. Benchmark before selecting format.
- No model architecture rewrite during feature ingestion; compare all four fairly with mean and RF.
- GNNet simulator prediction is distinct from real-network change impact; paired lab experiments required.
- No extra paid compute or main merge without explicit approval.
