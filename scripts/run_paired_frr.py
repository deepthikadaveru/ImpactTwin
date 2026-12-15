#!/usr/bin/env python3
"""Run a reviewed paired FRR bundle from the project Python on a local lab host."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from ipaddress import IPv4Interface
import json
import os
from pathlib import Path
import re
import subprocess
import time
from zipfile import ZipFile

from impacttwin.schemas import NetworkState
from impacttwin.services.cost_trial import read_ospf_snapshot
from impacttwin.services.exact_network import analyze

TRANSPORT = []


def cmd(args, timeout=60, check=True):
    result = subprocess.run([*TRANSPORT, *args], capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=timeout,
                            env={**os.environ, "DOCKER_HOST":"unix:///var/run/docker.sock"})
    if check and result.returncode:
        raise RuntimeError(f"{args[0]} failed ({result.returncode}): {(result.stderr or result.stdout).strip()[-2000:]}")
    return result


def docker(container,*args,timeout=30):
    return cmd(["docker","exec",container,*args],timeout=timeout).stdout


def host_path(path):
    return cmd(["wslpath", "-a", str(path)]).stdout.strip() if TRANSPORT else str(path)


def expected_ospf(design, mapping, ips):
    links, neighbors, peer_ips = [], [], {}
    for link in design["links"]:
        for a, b, side, peer, cost in (
            (link["source"], link["target"], "source", "target", "cost"),
            (link["target"], link["source"], "target", "source", "reverse_cost"),
        ):
            links.append({"source": a, "destination": b, "cost": link[cost], "capacity": None})
            neighbors.append([a, ips[mapping[b]], link[f"{side}_port"]])
            peer_ips[a, b] = str(IPv4Interface(link[f"{peer}_ip"]).ip)
    state = NetworkState(nodes=list(mapping), links=links,
                         flows=[{"source": a, "destination": b, "demand": 0}
                                for a in mapping for b in mapping if a != b])
    routes, _, _ = analyze(state)
    return {"routes": {f"{a}:{b}": {"metric": route["cost"],
                                    "next_hops": sorted(peer_ips[u, v] for u, v in route["edges"] if u == a)}
                       for (a, b), route in routes.items()}, "full_neighbors": sorted(neighbors)}


def run_side(root, side, meta, duration):
    directory=root/side
    topo=host_path(directory/"topology.clab.yml")
    name=meta["lab_name"]
    mapping=meta["device_mapping"]
    ips=meta["loopbacks"]
    containers={key:f"clab-{name}-{value}" for key,value in mapping.items()}
    design=json.loads((directory/"design.json").read_text())
    if not re.fullmatch(r"it-[a-f0-9]{16}(baseline|proposed)-v1",name):
        raise ValueError("Unexpected generated lab name.")
    existing=cmd(["docker","ps","-aq","--filter",f"label=containerlab={name}"]).stdout.strip()
    network=cmd(["docker","network","ls","--format","{{.Name}}"]).stdout.splitlines()
    if existing or name+"-mgmt" in network:
        raise RuntimeError("Lab identity already exists. Refusing to reuse it.")
    expected = expected_ospf(design, mapping, ips)
    probe_script = host_path(Path(__file__).resolve().parents[1] / "lab" / "udp_probe.pl")
    cmd(["containerlab","deploy","--dry-run","--topo",topo,"--timeout","45s"],timeout=65)
    # Always destroy only this freshly checked lab, even if deploy partially fails.
    try:
        cmd(["containerlab","deploy","--topo",topo,"--timeout","45s"],timeout=65)
        for container in containers.values():
            docker(container,"sh","-c","command -v tc && command -v ping && command -v vtysh")
        for link in design["links"]:
            for node,port,cap in ((link["source"],link["source_port"],link["capacity_mbps"]),
                                  (link["target"],link["target_port"],link["reverse_capacity_mbps"])):
                docker(containers[node],"tc","qdisc","replace","dev",port,"root","tbf",
                       "rate",f"{cap}mbit","burst","32kb","latency","50ms")
        # Verify installed next hops, metrics and Full neighbors twice before UDP workloads.
        probes=[(a,b) for a in containers for b in containers if a!=b]
        deadline=time.monotonic()+150
        consecutive=0
        while time.monotonic()<deadline:
            actual = read_ospf_snapshot(lambda a, command: docker(containers[a], "vtysh", "-c", command),
                                        {a: ips[mapping[a]] for a in containers})
            consecutive = consecutive + 1 if actual == expected else 0
            if consecutive>=2:break
            time.sleep(2)
        else:
            raise RuntimeError(f"OSPF state did not converge to the expected routes: {actual!r}")
        for a,b in probes:
            docker(containers[a],"ping","-I",ips[mapping[a]],"-c","1","-W","2",ips[mapping[b]],timeout=5)
        pids = {node: cmd(["docker", "inspect", "--format", "{{.State.Pid}}", name]).stdout.strip()
                for node, name in containers.items()}
        flows=[f for f in design["demands"] if f["mbps"]>0]
        def workload(item):
            i,f=item
            a, b = f["source"], f["target"]
            data = json.loads(cmd(["/usr/bin/perl", probe_script, "paired", pids[a], pids[b],
                                   str(round(f["mbps"] * 1_000_000)), ips[mapping[a]], ips[mapping[b]],
                                   str(45130 + i), str(f["packet_bytes"]), str(duration)],
                                  timeout=duration + 15).stdout)
            packets = data["sender_packets"]
            lost = packets - data["receiver_packets"]
            return {"source":f["source"],"target":f["target"],"packets":packets,"lost_packets":lost,
                    "drop_fraction":lost/packets,"receiver_mbps":data["receiver_goodput_bps"]/1e6,
                    "jitter_ms":None,"raw":data}
        with ThreadPoolExecutor(max_workers=max(1,len(flows))) as pool:
            outcomes=list(pool.map(workload,enumerate(flows)))
        evidence = {"configuration_sha256":meta["configuration_sha256"],"ospf":actual,"flows":outcomes,
                    "route_checks_before_workload":consecutive,"loopback_probes_passed":len(probes),
                    "queue_stats":{a:docker(c,"tc","-s","qdisc","show") for a,c in containers.items()}}
    finally:
        cmd(["containerlab","destroy","--topo",topo,"--timeout","45s"],timeout=65)
        remaining=cmd(["docker","ps","-aq","--filter",f"label=containerlab={name}"]).stdout.strip()
        networks=cmd(["docker","network","ls","--format","{{.Name}}"]).stdout.splitlines()
        if remaining or name+"-mgmt" in networks:
            raise RuntimeError("Scoped cleanup incomplete. Inspect "+str(topo))
    return evidence | {"cleanup_verified": True}


def main():
    global TRANSPORT
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle",type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--distro", help="Dedicated WSL distribution when running the project Python on Windows.")
    p.add_argument("--execute",action="store_true",help="Explicitly permit isolated local Docker deployment")
    args=p.parse_args()
    if not args.execute: p.error("Review bundle, then pass --execute on the dedicated lab host.")
    if args.distro:
        if os.name != "nt" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.distro):
            p.error("Use a valid local WSL distribution name on Windows.")
        TRANSPORT = ["wsl.exe", "--distribution", args.distro, "--user", "root", "--exec", "env",
                     "DOCKER_HOST=unix:///var/run/docker.sock"]
    elif os.name == "nt":
        p.error("Specify the dedicated local WSL distribution with --distro.")
    if args.out.exists():p.error("Output directory already exists.")
    # Accept only a bounded generated bundle and safe relative paths.
    with ZipFile(args.bundle) as z:
        if (len(z.infolist())>40 or len(set(z.namelist())) != len(z.namelist())
                or sum(x.file_size for x in z.infolist())>1_000_000):
            p.error("Bundle exceeds lab limits.")
        manifest=json.loads(z.read("experiment.json"))
        if manifest.get("format")!="impacttwin.paired-frr.v1":p.error("Unsupported bundle.")
        duration=manifest["duration_seconds"]
        if not isinstance(duration,(float,int)) or not 1<=duration<=10 or int(duration)!=duration:p.error("Use integer duration 1–10.")
        for info in z.infolist():
            if info.filename=="experiment.json":continue
            if not re.fullmatch(r"(baseline|proposed)/(topology\.clab\.yml|design\.json|manifest\.json|frr/configs/r[1-5]\.conf)",info.filename):
                p.error("Unexpected bundle member.")
            if sha256(z.read(info)).hexdigest()!=manifest["sha256"].get(info.filename):p.error("Bundle checksum mismatch.")
        if set(z.namelist())!=set(manifest["sha256"])|{"experiment.json"}:p.error("Bundle manifest mismatch.")
        # Local operator must trust and review topology/configuration content before execution.
        args.out.mkdir(parents=True)
        for info in z.infolist():
            path=args.out/info.filename
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(z.read(info))
    image=cmd(["docker","image","inspect","impacttwin/frr:1.0","--format","{{.Id}}"]).stdout.strip()
    cmd(["/usr/bin/perl", "-c", host_path(Path(__file__).resolve().parents[1] / "lab" / "udp_probe.pl")])
    result={"format":"impacttwin.frr-outcomes.v1","evidence":"local_frr_udp_receiver","image_id":image,
            "duration_seconds":duration,"bundle_sha256":sha256(args.bundle.read_bytes()).hexdigest(),
            "delay_status":"one_way_delay_not_measured"}
    for side in ("baseline","proposed"):
        result[side]=run_side(args.out.resolve(),side,manifest["sides"][side],int(duration))
        (args.out/(side+"-outcomes.json")).write_text(json.dumps(result[side],indent=2,allow_nan=False))
    (args.out/"outcomes.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(args.out/"outcomes.json")


if __name__=="__main__":
    main()
