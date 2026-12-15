"""Exercise existing checkpoint interventions without reading outcome labels."""
import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from impacttwin.gnn import campaign
from impacttwin.services.dataset_explorer import InterventionEdits
from impacttwin.services.gnnet_examples import load_example, source_root
from impacttwin.services import gnnet_forecast as engine
from impacttwin.studio_models import TopologyDocument

from benchmark_gnnet_catalog import peak_bytes


def finite_summary(result):
    assert [model["architecture"] for model in result["outputs"]] == list(engine.ARCHITECTURES)
    ids = []
    for model in result["outputs"]:
        assert len(model["checkpoint_sha256"]) == 64
        assert len(model["flows"]) == result["estimated_flows"]
        for flow in model["flows"]:
            assert set(flow["targets"]) == set(campaign.TARGETS)
            for measure in flow["targets"].values():
                assert all(isfinite(value) for value in measure.values())
                assert measure["delta"] == measure["proposed"] - measure["baseline"]
        ids.append([(flow["source"], flow["target"]) for flow in model["flows"]])
    assert all(pairs == ids[0] and len(pairs) == len(set(pairs)) for pairs in ids)
    return {k: result[k] for k in ("active_flows", "proposed_active_flows", "estimated_flows")} | {
        "abstained": len(result["abstentions"]),
        "sha256": sha256(json.dumps(result, sort_keys=True, allow_nan=False).encode()).hexdigest(),
        "checkpoints": {m["architecture"]: m["checkpoint_sha256"] for m in result["outputs"]},
    }


def verify():
    started = perf_counter()
    before = load_example(source_root(), "gnnet-25-quiet")
    flow = next(row for row in before.flows if row.offered_rate > 0 and len(row.route) >= 3)
    rate_key = json.dumps([flow.route[0], flow.route[-1]])
    direction = json.dumps(flow.route[:2])
    link = next(row for row in before.links if row.forward.bandwidth >= 20_000
                and [row.source, row.target] != flow.route[:2])
    cap = {json.dumps([link.source, link.target]): link.forward.bandwidth * .8}
    rate = {rate_key: flow.offered_rate * 1.15}
    cases = {
        "sham": {}, "capacity": {"capacities": cap}, "traffic": {"rates": rate},
        "direction_failure": {"failed": [direction]}, "router_failure": {"routers": [flow.route[1]]},
        "combined": {"capacities": cap, "rates": rate, "failed": [direction]},
    }
    records = {name: finite_summary(engine.forecast_edits(before, InterventionEdits(**edits)))
               for name, edits in cases.items()}
    assert records["combined"] == finite_summary(engine.forecast_edits(before, InterventionEdits(**cases["combined"])))
    assert records["sham"]["sha256"] != records["combined"]["sha256"]
    big = load_example(source_root(), "gnnet-50")
    records["gnnet_50_router"] = finite_summary(engine.forecast_edits(big, InterventionEdits(
        rates={json.dumps([big.flows[0].route[0], big.flows[0].route[-1]]): big.flows[0].offered_rate * .9})))

    path = Path("examples/synthetic-25-router.json")
    imported = json.loads(path.read_text(encoding="utf-8"))
    a = TopologyDocument.model_validate(imported["document"])
    b = a.model_copy(update={"demands": [a.demands[0].model_copy(update={"mbps": a.demands[0].mbps * 1.5}),
                                         *a.demands[1:]]})
    dimensions = []
    original = campaign.configuration_batch

    def check_mapping(graph, routes, shared, pairs):
        assert len(graph) == 25
        assert all(10_000 <= attrs["bandwidth"] <= 100_000 for _, _, attrs in graph.edges(data=True))
        x, edges = original(graph, routes, shared, pairs)
        assert x.shape[-2:] == (25, 18)
        assert edges.shape[0] == 2
        dimensions.append(list(x.shape))
        return x, edges

    with patch.object(campaign, "configuration_batch", check_mapping):
        custom = engine.forecast_custom(a, b)
    assert custom["status"] == "exploratory_transfer"
    records["custom_exploratory"] = finite_summary(custom) | {"feature_dimensions": dimensions}
    try:
        engine.forecast_custom(a.model_copy(update={"nodes": a.nodes[:-1]}), b)
    except ValueError as error:
        assert "25–50" in str(error)
    else:
        raise AssertionError("Unsupported router count returned an estimate.")
    with patch.object(engine, "safe_headroom", return_value=False):
        try:
            engine.forecast_edits(before, InterventionEdits())
        except engine.InferenceUnavailable:
            pass
        else:
            raise AssertionError("The low-memory guard returned estimates.")
    return {"configuration_only": True, "cases": records, "unsupported_size_abstained": True,
            "simulated_low_memory_abstained": True, "wall_seconds": perf_counter() - started, "peak_bytes": peak_bytes()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result = verify()
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
    print(json.dumps(result, indent=2, allow_nan=False))
