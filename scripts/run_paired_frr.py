#!/usr/bin/env python3
"""Run a reviewed paired FRR bundle on a dedicated Linux/WSL local Docker host.

No API launches privileged processes. Requires Containerlab, local Docker,
impacttwin/frr:1.0 and iperf3/tc inside that image. Uses a new lab per side.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import time
from zipfile import ZipFile


def cmd(args, timeout=60, check=True):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=check,
                          env={**os.environ, "DOCKER_HOST":"unix:///var/run/docker.sock"})


def docker(container,*args,timeout=30):
    return cmd(["docker","exec",container,*args],timeout=timeout).stdout


def run_side(root, side, meta, duration):
    directory=root/side
    topo=directory/"topology.clab.yml"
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
    cmd(["containerlab","deploy","--dry-run","--topo",str(topo),"--timeout","45s"],timeout=65)
    # Always destroy only this freshly checked lab, even if deploy partially fails.
    try:
        cmd(["containerlab","deploy","--topo",str(topo),"--timeout","45s"],timeout=65)
        for container in containers.values():
            docker(container,"sh","-c","command -v iperf3 && command -v tc && command -v ping")
        for link in design["links"]:
            for node,port,cap in ((link["source"],link["source_port"],link["capacity_mbps"]),
                                  (link["target"],link["target_port"],link["reverse_capacity_mbps"])):
                docker(containers[node],"tc","qdisc","replace","dev",port,"root","tbf",
                       "rate",f"{cap}mbit","burst","32kb","latency","50ms")
        # Require all remote loopbacks to be reachable twice; preserve installed OSPF routes.
        probes=[(a,b) for a in containers for b in containers if a!=b]
        deadline=time.monotonic()+150
        consecutive=0
        while time.monotonic()<deadline:
            good=True
            for a,b in probes:
                result=cmd(["docker","exec",containers[a],"ping","-I",ips[mapping[a]],"-c","1","-W","1",ips[mapping[b]]],timeout=5,check=False)
                good=good and result.returncode==0
            consecutive=consecutive+1 if good else 0
            if consecutive>=2:break
            time.sleep(2)
        else:
            raise RuntimeError("OSPF reachability did not converge.")
        routes={a:json.loads(docker(c,"vtysh","-c","show ip route ospf json")) for a,c in containers.items()}
        flows=[f for f in design["demands"] if f["mbps"]>0]
        for i,f in enumerate(flows):
            docker(containers[f["target"]],"iperf3","-s","-D","-1","-B",ips[mapping[f["target"]]],"-p",str(5201+i))
        def workload(item):
            i,f=item
            raw=docker(containers[f["source"]],"iperf3","-c",ips[mapping[f["target"]]],
                       "-B",ips[mapping[f["source"]]],"-p",str(5201+i),"-u",
                       "-b",f"{f['mbps']}M","-l",str(f["packet_bytes"]),"-t",str(duration),"-J",
                       "--get-server-output",timeout=duration+30)
            data=json.loads(raw)
            if data.get("error"):raise RuntimeError(data["error"])
            # Require receiver-side UDP statistics, not sender-side estimates.
            receiver=data.get("server_output_json",{}).get("end",{}).get("sum")
            if not receiver or not all(k in receiver for k in ("packets","lost_packets","bits_per_second","jitter_ms")):
                raise RuntimeError("Receiver UDP statistics unavailable.")
            packets=receiver["packets"]
            lost=receiver["lost_packets"]
            if packets<=0 or not 0<=lost<=packets:raise RuntimeError("Invalid receiver counters.")
            return {"source":f["source"],"target":f["target"],"packets":packets,"lost_packets":lost,
                    "drop_fraction":lost/packets,"receiver_mbps":receiver["bits_per_second"]/1e6,
                    "jitter_ms":receiver["jitter_ms"],"raw":data}
        with ThreadPoolExecutor(max_workers=max(1,len(flows))) as pool:
            outcomes=list(pool.map(workload,enumerate(flows)))
        return {"configuration_sha256":meta["configuration_sha256"],"routes":routes,"flows":outcomes,
                "queue_stats":{a:docker(c,"tc","-s","qdisc","show") for a,c in containers.items()}}
    finally:
        cmd(["containerlab","destroy","--topo",str(topo),"--timeout","45s"],timeout=65)
        remaining=cmd(["docker","ps","-aq","--filter",f"label=containerlab={name}"]).stdout.strip()
        networks=cmd(["docker","network","ls","--format","{{.Name}}"]).stdout.splitlines()
        if remaining or name+"-mgmt" in networks:
            raise RuntimeError("Scoped cleanup incomplete. Inspect "+str(topo))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle",type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--execute",action="store_true",help="Explicitly permit isolated local Docker deployment")
    args=p.parse_args()
    if not args.execute: p.error("Review bundle, then pass --execute on the dedicated lab host.")
    if os.name=="nt":p.error("Run inside the dedicated Linux/WSL lab environment.")
    if args.out.exists():p.error("Output directory already exists.")
    # Accept only a bounded generated bundle and safe relative paths.
    with ZipFile(args.bundle) as z:
        if len(z.infolist())>40 or sum(x.file_size for x in z.infolist())>1_000_000:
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
