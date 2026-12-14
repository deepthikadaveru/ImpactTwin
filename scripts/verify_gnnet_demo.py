"""Verify a real four-model blind demo against an isolated running catalog API."""
import argparse
import json
from time import perf_counter
from urllib.request import Request, urlopen


def verify(api_url):
    def call(path, method="GET"):
        started = perf_counter()
        with urlopen(Request(api_url + "/api/dataset-explorer" + path, method=method), timeout=60) as response:
            data = json.load(response)
        return data, round((perf_counter() - started) * 1000, 2)

    inventory, inventory_ms = call("/inventory")
    results, search_ms = call("/scenarios?node_count=25&limit=100")
    scenario = next(row for row in results["items"] if row["provenance"]["row"] == 11)
    path = "/scenarios/" + scenario["id"]
    config, config_ms = call(path)
    prediction, predict_ms = call(path + "/predictions", "POST")
    assert prediction["comparison"] is None and "actuals" not in config
    assert len(prediction["predictions"]["outputs"]) == 4
    run = "/runs/" + prediction["id"]
    assert call(run)[0] == prediction
    result, reveal_ms = call(run + "/reveal", "POST")
    assert call(run + "/reveal", "POST")[0] == result == call(run)[0]
    comparison = result["comparison"]
    document = config["document"]
    configured_arcs = {(link["source"], link["target"]) for link in document["links"]}
    configured_arcs.update((link["target"], link["source"]) for link in document["links"] if link["reverse"])
    assert {(row["source"], row["target"]) for row in comparison["directed_port_actuals"]} == configured_arcs
    configured_flows = {(flow["route"][0], flow["route"][-1]) for flow in document["flows"] if flow["offered_rate"]}
    assert {(row["source"], row["target"]) for row in comparison["actuals"]} == configured_flows
    outputs = prediction["predictions"]["outputs"]
    assert {item["checkpoint_sha256"] for item in outputs} == {
        item["checkpoint_sha256"] for item in comparison["models"]
    }
    return {"inventory": inventory, "scenario": scenario, "run_id": prediction["id"],
            "timings_ms": {"inventory": inventory_ms, "search": search_ms, "config": config_ms,
                           "predict": predict_ms, "reveal": reveal_ms},
            "estimated_flows": prediction["predictions"]["estimated_flows"],
            "abstentions": len(prediction["predictions"]["abstentions"]),
            "directed_port_observations": len(comparison["directed_port_actuals"]),
            "comparisons": comparison["models"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8016")
    args = parser.parse_args()
    print(json.dumps(verify(args.api.rstrip("/")), indent=2))
