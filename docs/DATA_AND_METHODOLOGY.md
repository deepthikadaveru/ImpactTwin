# Data and methodology
Primary labels must come from actual measured lab runs. A plan is not a label. Store scenario/topology fingerprint, pre-change graph/state, proposed change, pre-change prediction/model version, command evidence, post-change metrics, observed deltas, recovery outcome and tool versions. Keep unknowns null.

Automated campaign: generate/deduplicate scenarios → baseline capture → pre-change prediction → apply approved change → bounded convergence wait → collect routes/RTT/loss/reachability → restore → verify → validate → persist. Failed runs remain in audit history but are excluded from supervised labels when targets are invalid.

Avoid leakage by holding out topology/scenario groups; repetitions of the same topology/change must not cross splits. Compare simple baselines and report MAE, RMSE, R² when meaningful, inference latency, failure rate and restoration success rate. Container emulation does not perfectly reproduce physical networks.
