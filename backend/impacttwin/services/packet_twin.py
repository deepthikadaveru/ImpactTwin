"""Bounded packet-level virtual network experiment for Studio UDP designs.

This is an independent FIFO simulator, not FRR telemetry or GNNet ground truth.
All rates are Mbps, packet sizes bytes, times seconds internally. No external
processes, network access, or outcome labels are involved.
"""
from collections import deque
from fractions import Fraction
from heapq import heappop, heappush
from math import ceil, fsum, isfinite, ulp
import networkx as nx

MAX_PACKETS = 30000
MAX_EVENTS = 1000000


def prepare(document):
    graph = nx.DiGraph()
    graph.add_nodes_from(n.id for n in document.nodes)
    for link in document.links:
        for a,b,cost,cap in ((link.source,link.target,link.cost,link.capacity_mbps),
                             (link.target,link.source,link.reverse_cost,link.reverse_capacity_mbps)):
            if cost is None:
                continue
            if cap is None or not isfinite(cap) or cap <= 0:
                raise ValueError("Set a capacity for every active link direction.")
            graph.add_edge(a,b,cost=cost,capacity=cap)
    flows = []
    for f in document.demands:
        if not f.mbps:
            continue
        if f.protocol != "UDP":
            raise ValueError("The packet twin currently supports constant-rate UDP only.")
        try:
            routes = nx.all_shortest_paths(graph,f.source,f.target,weight="cost")
            # Bound equal-cost enumeration rather than silently truncating paths.
            from itertools import islice
            paths = sorted(islice(routes,65))
            if len(paths)>64:
                raise ValueError("More than 64 equal-cost paths: simplify routing before simulation.")
        except nx.NetworkXNoPath:
            paths=[]
        flows.append((f,paths))
    return graph,flows


def simulate(document, duration=1., buffer_packets=32, propagation_ms=1.):
    if not isfinite(duration) or not 0<duration<=10 or not isinstance(buffer_packets,int) or not 0<=buffer_packets<=1024 or not isfinite(propagation_ms) or not 0<=propagation_ms<=1000:
        raise ValueError('Invalid simulation duration, buffer or propagation setting.')
    graph,flows=prepare(document)
    intervals=[8*f.packet_bytes/(f.mbps*1e6) for f,_ in flows]
    # Count starts in [0, duration) using the configured decimal values.
    # Floating division can round an exact integer upward and add a boundary packet.
    window = Fraction(str(duration))
    counts = [ceil(window * Fraction(str(f.mbps)) * 1_000_000 / (8 * f.packet_bytes)) for f, _ in flows]
    generated=sum(counts)
    if generated>MAX_PACKETS:
        raise ValueError(f"Experiment would generate {generated} packets; reduce duration or traffic (limit {MAX_PACKETS}).")
    queues={edge:deque() for edge in graph.edges}
    events=[]; serial=0
    records=[]
    for i,(f,paths) in enumerate(flows):
        interval=intervals[i]
        count=counts[i]
        records.append({"source":f.source,"target":f.target,"generated":count,"delivered":0,"dropped":0,"delays":[]})
        for j in range(count):
            if not paths:
                records[i]["dropped"]+=1
                continue
            route=paths[j%len(paths)]
            start=j*interval
            heappush(events,(start,serial,i,route,0,start))
            serial+=1
    processed=0
    while events:
        now,_,i,path,hop,start=heappop(events)
        processed+=1
        if processed>MAX_EVENTS:
            raise ValueError("Experiment exceeds the bounded packet-event budget.")
        record=records[i]
        if hop==len(path)-1:
            record["delivered"]+=1
            record["delays"].append((now-start)*1000)
            continue
        edge=path[hop],path[hop+1]
        q=queues[edge]
        while q and q[0] - now <= 4 * ulp(max(q[0], now)):
            q.popleft()
        # buffer counts waiting packets, in addition to one in service.
        if len(q)>=buffer_packets+1:
            record["dropped"]+=1
            continue
        finish=max(now,q[-1] if q else now)+8*flows[i][0].packet_bytes/(graph.edges[edge]["capacity"]*1e6)
        q.append(finish)
        heappush(events,(finish+propagation_ms/1000,serial,i,path,hop+1,start))
        serial+=1
    for i,r in enumerate(records):
        delays=r.pop("delays")
        mean=fsum(delays)/len(delays) if delays else None
        r["delay_ms"]=mean
        r["delay_variance_ms2"]=fsum((v-mean)**2 for v in delays)/len(delays) if delays else None
        r["drop_fraction"]=r["dropped"]/r["generated"] if r["generated"] else None
        # Delivered bits from the generated cohort, normalized by its injection window.
        r["delivered_cohort_mbps"]=r["delivered"]*flows[i][0].packet_bytes*8/(duration*1e6)
        if r["generated"]!=r["delivered"]+r["dropped"]:
            raise RuntimeError("Packet conservation failed.")
    return records


def paired_twin(baseline,proposal,duration,buffer_packets,propagation_ms):
    before=simulate(baseline,duration,buffer_packets,propagation_ms)
    after=simulate(proposal,duration,buffer_packets,propagation_ms)
    return {"evidence":"synthetic_packet_simulation","routing":"positive-cost shortest paths; round-robin equal-cost paths",
            "assumptions":{"duration_seconds":duration,"queue_waiting_packets":buffer_packets,
                           "per_hop_propagation_ms":propagation_ms,"workload":"constant-rate UDP; drain all generated packets"},
            "baseline":before,"proposed":after}
