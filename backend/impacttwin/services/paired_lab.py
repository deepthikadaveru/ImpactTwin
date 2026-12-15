"""Prepare a paired isolated FRR experiment; execution is deliberately local."""
from hashlib import sha256
from ipaddress import IPv4Network
from math import isclose
from uuid import uuid4
import json

from ..studio_models import TopologyDocument
from .studio_lab import plan_bundle


def configuration_sha256(document):
    return sha256(document.model_dump_json().encode()).hexdigest()


def prepare_pair(baseline, proposed, duration):
    if not 1 <= duration <= 10 or int(duration) != duration:
        raise ValueError("Lab traffic duration must be an integer from 1–10 seconds.")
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
        sides[side]={"configuration_sha256":configuration_sha256(document),
                     "lab_name":plan["lab_name"],"device_mapping":manifest["device_mapping"],"loopbacks":manifest["loopbacks"]}
        files.update({side+"/"+name:value for name,value in bundle.items()})
    receipt={"format":"impacttwin.paired-frr.v1","duration_seconds":duration,"sides":sides,
             "sha256":{name:sha256(value.encode()).hexdigest() for name,value in files.items()}}
    files["experiment.json"]=json.dumps(receipt,indent=2)+"\n"
    return files


def review_receipt(baseline, proposed, receipt):
    """Validate imported operator evidence against the exact original designs."""
    if not isinstance(receipt,dict) or receipt.get("format")!="impacttwin.frr-outcomes.v1":
        raise ValueError("Unsupported FRR outcome receipt.")
    duration=receipt.get("duration_seconds")
    if type(duration) not in (int,float) or not 1<=duration<=10 or int(duration)!=duration:
        raise ValueError("Invalid recorded duration.")
    cleaned={}
    for side,doc in (("baseline",baseline),("proposed",proposed)):
        data=receipt.get(side)
        if not isinstance(data,dict) or data.get("configuration_sha256")!=configuration_sha256(doc):
            raise ValueError("Receipt does not match the current "+side+" configuration.")
        expected={(f.source,f.target):f for f in doc.demands if f.mbps>0}
        rows=data.get("flows")
        if not isinstance(rows,list) or len(rows)!=len(expected):
            raise ValueError("Receipt has incomplete flow coverage.")
        seen=set()
        output=[]
        for row in rows:
            if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ("source","target")):
                raise ValueError("Malformed receiver row.")
            pair=(row["source"],row["target"])
            if pair not in expected or pair in seen:
                raise ValueError("Unexpected or duplicate receiver flow.")
            seen.add(pair)
            packets,lost=row.get("packets"),row.get("lost_packets")
            if type(packets)!=int or type(lost)!=int or packets<=0 or not 0<=lost<=packets:
                raise ValueError("Invalid receiver packet counters.")
            rate, jitter = row.get("receiver_mbps"), row.get("jitter_ms")
            if (type(rate) not in (int, float) or not 0 <= rate < float("inf")
                    or (jitter is not None and (type(jitter) not in (int, float) or not 0 <= jitter < float("inf")))):
                raise ValueError("Invalid receiver metric.")
            raw = row.get("raw")
            if isinstance(raw, dict) and "receiver_window_seconds" in raw:
                window = raw["receiver_window_seconds"]
                payload = (packets - lost) * expected[pair].packet_bytes
                if (type(window) not in (int, float) or not 0 < window <= duration + 2
                        or raw.get("sender_packets") != packets or raw.get("receiver_packets") != packets - lost
                        or raw.get("receiver_payload_bytes") != payload
                        or not isclose(rate, payload * 8 / (window * 1e6), rel_tol=1e-9, abs_tol=1e-12)):
                    raise ValueError("Receiver goodput disagrees with the recorded packet counters and receive window.")
            output.append({"source":pair[0],"target":pair[1],"drop_fraction":lost/packets,
                           "receiver_mbps":rate,"jitter_ms":jitter,
                           "packets":packets,"lost_packets":lost})
        cleaned[side]=output
    return cleaned | {"duration_seconds":duration,"evidence":"operator_imported_frr_receipt",
                      "configuration_sha256":{"baseline":configuration_sha256(baseline),
                                              "proposed":configuration_sha256(proposed)},
                      "bundle_sha256":receipt.get("bundle_sha256"),
                      "configuration_match":True,"authenticity":"not_independently_attested",
                      "delay_status":"one_way_delay_not_measured"}
