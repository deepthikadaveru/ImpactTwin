"""Prepare a paired isolated FRR experiment; execution is deliberately local."""
from hashlib import sha256
from ipaddress import IPv4Network
from uuid import uuid4
import json

from ..studio_models import TopologyDocument
from .studio_lab import plan_bundle


def prepare_pair(baseline, proposed, duration):
    if not 1 <= duration <= 10:
        raise ValueError("Lab traffic duration must be 1–10 seconds.")
    token = uuid4().hex[:16]
    files = {}
    sides = {}
    for side, document in (("baseline", baseline), ("proposed", proposed)):
        raw = document.model_dump(mode="json")
        # Isolated lab addresses only; preserve direction, costs, rates and device IDs.
        for i, link in enumerate(raw["links"]):
            subnet = IPv4Network((int(IPv4Network("10.64.0.0/16").network_address)+4*i,30))
            a,b = subnet.hosts()
            link.update(source_ip=f"{a}/30",target_ip=f"{b}/30",source_port=f"eth{i+1}",target_port=f"eth{i+1}")
            if link["capacity_mbps"] is None or link["reverse_capacity_mbps"] is None:
                raise ValueError("Specify capacity in both directions for every lab link.")
            if not .1 <= link["capacity_mbps"] <= 100 or not .1 <= link["reverse_capacity_mbps"] <= 100:
                raise ValueError("Lab shaping supports 0.1–100 Mb/s per direction.")
        if any(f.protocol!="UDP" or not 64<=f.packet_bytes<=1400 for f in document.demands if f.mbps):
            raise ValueError("Lab workloads require UDP payloads of 64–1400 bytes.")
        if len([f for f in document.demands if f.mbps])>8 or sum(f.mbps for f in document.demands)>20:
            raise ValueError("Lab workload limit: eight active flows, 20 Mb/s total per state.")
        plan,bundle=plan_bundle(token+side,1,TopologyDocument.model_validate(raw))
        if not bundle:
            raise ValueError(side+": "+" ".join(plan["blockers"]))
        manifest=json.loads(bundle["manifest.json"])
        sides[side]={"configuration_sha256":sha256(document.model_dump_json().encode()).hexdigest(),
                     "lab_name":plan["lab_name"],"device_mapping":manifest["device_mapping"],"loopbacks":manifest["loopbacks"]}
        files.update({side+"/"+name:value for name,value in bundle.items()})
    receipt={"format":"impacttwin.paired-frr.v1","duration_seconds":duration,"sides":sides,
             "sha256":{name:sha256(value.encode()).hexdigest() for name,value in files.items()}}
    files["experiment.json"]=json.dumps(receipt,indent=2)+"\n"
    return files
