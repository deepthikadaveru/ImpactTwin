"""Bounded local FRR cost intervention with matched ICMP sham control."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from statistics import mean
from time import monotonic, sleep

from ..schemas import NetworkState
from .exact_network import analyze
from .lab import ROUTERS
from .topology import load_topology


NODES = sorted(ROUTERS)
ADDRESSES = {r: f"10.255.0.{r[1:]}" for r in NODES}
SOURCE, DESTINATION = "r1", "r5"
BASE_COST, HIGH_COST = 10, 50
PAIRS = [(src, dst) for src in NODES for dst in NODES if src != dst]


def parse_ping(output, count):
    summary = re.search(r"(\d+) packets transmitted, (\d+) packets received", output)
    if not summary or int(summary[1]) != count:
        raise ValueError("Incomplete or unrecognized ICMP summary.")
    received = int(summary[2])
    samples = [float(ms) for ms in re.findall(r"\btime=([0-9.]+) ms", output)]
    if len(samples) != received or received > count:
        raise ValueError("ICMP reply count differs from recorded RTT samples.")
    return {"transmitted": count, "received": received, "packet_loss_rate": (count - received) / count,
            "rtt_ms": mean(samples) if samples else None, "samples_ms": samples}


def save_report(path, report):
    pending = path.with_suffix(".pending")
    pending.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    pending.replace(path)


class CostTrial:
    def __init__(self, lab):
        self.lab = lab
        containers = lab.containers()
        if containers.keys() != ROUTERS:
            raise RuntimeError("All five isolated lab routers must be running.")
        self.ids = {router: data["ID"] for router, data in containers.items()}
        self.links = [tuple(tuple(ep.split(":")) for ep in link["endpoints"])
                      for link in load_topology()["topology"]["links"]]

    def frr(self, router, *commands):
        return self.lab.exec(self.ids[router], ["vtysh", *(arg for cmd in commands for arg in ("-c", cmd))])

    def configure(self, cost):
        reply = self.frr(SOURCE, "configure terminal", "interface eth1", f"ip ospf cost {cost}")
        if reply.strip():
            raise RuntimeError(f"Unexpected FRR response during cost change: {reply.strip()}")

    def interfaces(self):
        return {router: json.loads(self.frr(router, "show ip ospf interface json"))["interfaces"] for router in NODES}

    def expected(self, interfaces, cost):
        configured, peer_ip = [], {}
        for a, b in self.links:
            for (src, port), (dst, peer) in ((a, b), (b, a)):
                current = interfaces[src][port]
                if not current["ifUp"] or not current["ospfEnabled"] or current["area"] != "0.0.0.0":
                    raise RuntimeError(f"{src}:{port} is outside the supported OSPF baseline.")
                configured.append({"source": src, "destination": dst,
                                   "cost": cost if (src, port) == (SOURCE, "eth1") else current["cost"],
                                   "capacity": current["bandwidthMbit"] * 1_000_000})
                peer_ip[src, dst] = interfaces[dst][peer]["ipAddress"]
        state = NetworkState(nodes=NODES, links=configured,
                             flows=[{"source": src, "destination": dst, "demand": 0} for src, dst in PAIRS])
        flows, _, _ = analyze(state)
        return {f"{src}:{dst}": {"metric": r["cost"],
                               "next_hops": sorted(peer_ip[edge] for edge in r["edges"] if edge[0] == src),
                               "edges": r["edges"]}
                for (src, dst), r in flows.items()}

    def snapshot(self):
        current = {}
        neighbors = []
        for router in NODES:
            entries = json.loads(self.frr(router, "show ip route ospf json"))
            for _, dst in (pair for pair in PAIRS if pair[0] == router):
                selected = [row for row in entries.get(f"{ADDRESSES[dst]}/32", [])
                            if row.get("installed") and row.get("selected")]
                if len(selected) == 1:
                    row = selected[0]
                    next_hops = sorted(h["ip"] for h in row["nexthops"] if h.get("fib") and h.get("active") and "ip" in h)
                    current[f"{router}:{dst}"] = {"metric": row["metric"], "next_hops": next_hops}
            state = json.loads(self.frr(router, "show ip ospf neighbor json")).get("neighbors", {})
            neighbors.extend([router, peer, row["ifaceName"].split(":")[0]]
                             for peer, rows in state.items() for row in rows if row["converged"] == "Full")
        port = json.loads(self.frr(SOURCE, "show ip ospf interface eth1 json"))["interfaces"]["eth1"]
        return {"cost": port["cost"], "routes": current, "full_neighbors": sorted(neighbors)}

    def converge(self, expected, cost, timeout=65):
        neighbors = sorted([a[0], ADDRESSES[b[0]], a[1]] for pair in self.links for a, b in (pair, pair[::-1]))
        routes = {key: {field: row[field] for field in ("metric", "next_hops")} for key, row in expected.items()}
        start = monotonic()
        matched = 0
        while monotonic() - start < timeout:
            current = self.snapshot()
            if current == {"cost": cost, "routes": routes, "full_neighbors": neighbors}:
                matched += 1
                if matched == 2:
                    return current | {"poll_elapsed_seconds": monotonic() - start}
            else:
                matched = 0
            sleep(.75)
        raise RuntimeError(f"FRR did not confirm expected cost, neighbor and route state at cost {cost}.")

    def probe(self, source, destination, count):
        command = ["ping", "-n", "-I", ADDRESSES[source], "-c", str(count), "-i", "0.2", "-W", "1",
                   ADDRESSES[destination]]
        return parse_ping(self.lab.exec(self.ids[source], command, allowed=(0, 1)), count)

    def verify_rebuilt(self):
        configs = {router: self.frr(router, "show running-config") for router in NODES}
        for router, config in configs.items():
            if (f"hostname {router}" not in config or f"ospf router-id {ADDRESSES[router]}" not in config
                    or "ip ospf passive" not in config or re.search(r"warning|failed to process", config, re.I)):
                raise RuntimeError(f"Unexpected running configuration for {router}.")
        interfaces = self.interfaces()
        expected = self.expected(interfaces, BASE_COST)
        baseline = self.converge(expected, BASE_COST)
        reachability = {f"{src}:{dst}": self.probe(src, dst, 1)["received"] == 1 for src, dst in PAIRS}
        if not all(reachability.values()):
            raise RuntimeError("Rebuilt lab failed baseline loopback reachability.")
        return interfaces, expected, {"verified_running_configs": sorted(configs), "snapshot": baseline,
                                       "loopback_reachability": reachability}

    def run(self, path: Path, repetitions, packets):
        interfaces, baseline, readiness = self.verify_rebuilt()
        manifest = {"provenance": "local FRR lab · observed ICMP RTT and installed routes",
                    "target": "R1 eth1", "source": SOURCE, "destination": DESTINATION,
                    "started_at": datetime.now(timezone.utc).isoformat(), "readiness": readiness,
                    "probe": {"protocol": "ICMP echo", "count": packets, "interval_seconds": .2, "payload_bytes": 56},
                    "trials": [], "restoration_pending": False}
        for repeat in range(repetitions):
            order = ("sham", "ospf_cost_change") if repeat % 2 == 0 else ("ospf_cost_change", "sham")
            for action in order:
                cost = BASE_COST if action == "sham" else HIGH_COST
                expected = self.expected(interfaces, cost)
                trial = {"action": action, "repetition": repeat + 1, "phases": [], "restoration_verified": False}
                manifest["trials"].append(trial)
                self.collect(trial, "baseline", baseline, BASE_COST, packets)
                manifest["restoration_pending"] = True
                save_report(path, manifest)
                try:
                    self.configure(cost)
                    self.collect(trial, "changed", expected, cost, packets)
                finally:
                    self.configure(BASE_COST)
                    self.collect(trial, "restored", baseline, BASE_COST, packets)
                    reachability = {f"{src}:{dst}": self.probe(src, dst, 1)["received"] == 1 for src, dst in PAIRS}
                    trial["restored_reachability"] = reachability
                    trial["restoration_verified"] = all(reachability.values())
                    manifest["restoration_pending"] = not trial["restoration_verified"]
                    save_report(path, manifest)
                    if manifest["restoration_pending"]:
                        raise RuntimeError("Stop: restored routes passed but loopback reachability did not.")
        manifest["completed_at"] = datetime.now(timezone.utc).isoformat()
        save_report(path, manifest)
        return manifest

    def collect(self, trial, phase, expected, cost, count):
        snapshot = self.converge(expected, cost)
        trial["phases"].append({"phase": phase, "cost": cost, "calculated": expected, "installed": snapshot,
                                "measured": self.probe(SOURCE, DESTINATION, count)})
