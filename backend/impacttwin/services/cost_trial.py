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
FAILURE = (("r1", "eth1"), ("r2", "eth1"))
SHAPER = "42:"
MODES = ("ospf_cost_change", "link_failure", "bandwidth_change", "traffic_change", "bandwidth_and_traffic")
TRAFFIC_SHAM = "traffic_sham"
TRAFFIC_MODES = (*MODES[2:], TRAFFIC_SHAM)
LOW_RATE, HIGH_RATE = 1_000_000, 8_000_000
CAP_KBIT = 2000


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


def read_ospf_snapshot(frr, addresses):
    routes, neighbors = {}, []
    for router in addresses:
        entries = json.loads(frr(router, "show ip route ospf json"))
        for destination, address in addresses.items():
            if destination == router:
                continue
            selected = [row for row in entries.get(f"{address}/32", [])
                        if row.get("installed") and row.get("selected")]
            if len(selected) == 1:
                row = selected[0]
                next_hops = sorted(h["ip"] for h in row["nexthops"] if h.get("fib") and h.get("active") and "ip" in h)
                routes[f"{router}:{destination}"] = {"metric": row["metric"], "next_hops": next_hops}
        state = json.loads(frr(router, "show ip ospf neighbor json")).get("neighbors", {})
        neighbors.extend([router, peer, row["ifaceName"].split(":")[0]]
                         for peer, rows in state.items() for row in rows if row["converged"] == "Full")
    return {"routes": routes, "full_neighbors": sorted(neighbors)}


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

    def expected(self, interfaces, cost, *, failed=False):
        configured, peer_ip = [], {}
        for a, b in self.links:
            if failed and {a, b} == set(FAILURE):
                continue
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

    def interface_flags(self, node, interface):
        return json.loads(self.lab.exec(self.ids[node], ["ip", "-j", "link", "show", "dev", interface]))[0]["flags"]

    def set_link(self, up):
        for node, interface in FAILURE:
            self.lab.exec(self.ids[node], ["ip", "link", "set", "dev", interface, "up" if up else "down"])

    def qdisc(self):
        rows = json.loads(self.lab.exec(self.ids[SOURCE], ["tc", "-j", "-s", "qdisc", "show", "dev", "eth1"]))
        if len(rows) != 1 or not rows[0].get("root"):
            raise RuntimeError("Unsupported qdisc hierarchy on R1 eth1.")
        return rows[0]

    def port_counters(self):
        command = ["ip", "-j", "-s", "link", "show", "dev", "eth1"]
        return json.loads(self.lab.exec(self.ids[SOURCE], command))[0]["stats64"]["tx"]

    def set_bandwidth(self):
        root = self.qdisc()
        if (root["kind"], root["handle"]) != ("noqueue", "0:"):
            raise RuntimeError("R1 eth1 does not have its verified noqueue baseline.")
        self.lab.exec(self.ids[SOURCE], ["tc", "qdisc", "add", "dev", "eth1", "root", "handle", SHAPER,
                                       "tbf", "rate", f"{CAP_KBIT}kbit", "burst", "16kb", "latency", "100ms"])

    def restore(self, action):
        if action == "link_failure":
            self.set_link(True)
        if action in ("bandwidth_change", "bandwidth_and_traffic"):
            current = self.qdisc()
            if (current["kind"], current["handle"]) == ("tbf", SHAPER):
                self.lab.exec(self.ids[SOURCE], ["tc", "qdisc", "del", "dev", "eth1", "root", "handle", SHAPER])
            restored = self.qdisc()
            if (restored["kind"], restored["handle"]) != ("noqueue", "0:"):
                raise RuntimeError("R1 eth1 did not return to its noqueue baseline.")
        if action in ("ospf_cost_change", "sham"):
            self.configure(BASE_COST)

    def apply(self, action):
        if action == "link_failure":
            self.set_link(False)
        elif action in ("bandwidth_change", "bandwidth_and_traffic"):
            self.set_bandwidth()
        elif action in ("ospf_cost_change", "sham"):
            self.configure(HIGH_COST if action == "ospf_cost_change" else BASE_COST)

    def snapshot(self):
        snapshot = read_ospf_snapshot(self.frr, ADDRESSES)
        port = json.loads(self.frr(SOURCE, "show ip ospf interface eth1 json")).get("interfaces", {}).get("eth1")
        up = {node: "UP" in self.interface_flags(node, interface) for node, interface in FAILURE}
        return snapshot | {"cost": port.get("cost") if port else None, "link_admin_up": up}

    def converge(self, expected, cost, timeout=80, *, failed=False):
        neighbors = sorted([a[0], ADDRESSES[b[0]], a[1]] for pair in self.links
                           if not failed or set(pair) != set(FAILURE) for a, b in (pair, pair[::-1]))
        routes = {key: {field: row[field] for field in ("metric", "next_hops")} for key, row in expected.items()}
        start = monotonic()
        matched = 0
        while monotonic() - start < timeout:
            current = self.snapshot()
            cost_matches = failed or current["cost"] == cost
            if (cost_matches and current["routes"] == routes and current["full_neighbors"] == neighbors
                    and current["link_admin_up"] == {node: not failed for node, _ in FAILURE}):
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

    def run(self, path: Path, repetitions, packets, modes=("ospf_cost_change",), *, resume=False):
        interfaces, baseline, readiness = self.verify_rebuilt()
        protocol = {"repetitions": repetitions, "packets": packets, "modes": list(modes)}
        manifest = {"provenance": "local FRR lab · installed routes and observed ICMP/UDP",
                    "target": "R1 eth1", "source": SOURCE, "destination": DESTINATION,
                    "started_at": datetime.now(timezone.utc).isoformat(), "readiness": readiness,
                    "probe": {"protocol": "ICMP echo", "count": packets, "interval_seconds": .2, "payload_bytes": 56},
                    "trials": [], "restoration_pending": False, "protocol": protocol}
        if resume:
            manifest = json.loads(path.read_text(encoding="utf-8"))
            if manifest.get("protocol") != protocol or manifest["restoration_pending"]:
                raise ValueError("Resume requires the original protocol and verified restoration.")
            if manifest.get("completed_at"):
                return manifest
            incomplete = [row for row in manifest["trials"] if len(row["phases"]) != 3]
            manifest.setdefault("interrupted_trials", []).extend(incomplete)
            manifest["trials"] = [row for row in manifest["trials"] if row not in incomplete]
        completed = {(row["repetition"], row["action"]) for row in manifest["trials"]}
        sham = TRAFFIC_SHAM if TRAFFIC_SHAM in modes else "sham"
        interventions = tuple(mode for mode in modes if mode != TRAFFIC_SHAM)
        for repeat in range(repetitions):
            order = (sham, *interventions) if repeat % 2 == 0 else (*reversed(interventions), sham)
            for action in order:
                if (repeat + 1, action) in completed:
                    continue
                cost = HIGH_COST if action == "ospf_cost_change" else BASE_COST
                failed = action == "link_failure"
                if action in TRAFFIC_MODES:
                    qdisc = self.qdisc()
                    if (qdisc["kind"], qdisc["handle"]) != ("noqueue", "0:"):
                        raise RuntimeError("Traffic experiments require the original unshaped R1 eth1.")
                expected = self.expected(interfaces, cost, failed=failed)
                trial = {"action": action, "repetition": repeat + 1, "phases": [], "restoration_verified": False}
                manifest["trials"].append(trial)
                self.collect(trial, "baseline", baseline, BASE_COST, packets)
                manifest["restoration_pending"] = True
                save_report(path, manifest)
                try:
                    self.apply(action)
                    self.collect(trial, "changed", expected, cost, packets, failed=failed)
                finally:
                    self.restore(action)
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

    def collect(self, trial, phase, expected, cost, count, *, failed=False):
        snapshot = self.converge(expected, cost, failed=failed)
        row = {"phase": phase, "cost": None if failed else cost, "calculated": expected,
               "installed": snapshot, "measured": self.probe(SOURCE, DESTINATION, count)}
        if trial["action"] in TRAFFIC_MODES:
            shaped = phase == "changed" and trial["action"] in ("bandwidth_change", "bandwidth_and_traffic")
            rate = HIGH_RATE if phase == "changed" or trial["action"] in ("bandwidth_change", TRAFFIC_SHAM) else LOW_RATE
            before = self.qdisc()
            expected_kind = ("tbf", SHAPER) if shaped else ("noqueue", "0:")
            if (before["kind"], before["handle"]) != expected_kind:
                raise RuntimeError("Observed root qdisc differs from the expected intervention state.")
            if shaped and before["options"].get("rate") != CAP_KBIT * 1000 // 8:
                raise RuntimeError(f"Unexpected verified TBF rate in {before['options']!r}.")
            port_before = self.port_counters()
            traffic = self.lab.udp_probe(self.ids["r1"], self.ids["r2"], rate)
            port_after = self.port_counters()
            after = self.qdisc()
            if any(before[key] != after[key] for key in ("kind", "handle", "options")):
                raise RuntimeError("Qdisc changed during the receiver measurement.")
            qdisc_deltas = {key: after[key] - before[key] for key in ("drops", "overlimits", "packets")}
            tx_deltas = {key: port_after[key] - port_before[key] for key in ("bytes", "packets", "dropped")}
            if min(*qdisc_deltas.values(), *tx_deltas.values()) < 0:
                raise RuntimeError("Observed counter reset during traffic measurement.")
            row["traffic"] = traffic | {"qdisc": before["kind"], "configured_cap_bps": CAP_KBIT * 1000 if shaped else None,
                                        "qdisc_delta": qdisc_deltas, "interface_tx_delta": tx_deltas}
        trial["phases"].append(row)
