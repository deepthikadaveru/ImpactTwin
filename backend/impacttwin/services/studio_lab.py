"""Prepare a static Containerlab bundle from a saved Studio revision."""

from hashlib import sha256
from io import BytesIO
from ipaddress import IPv4Network
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import networkx as nx
import yaml

from ..studio_models import TopologyDocument
from .topology import validate_topology

IMAGE = "impacttwin/frr:1.0"
PRIVATE_NETWORKS = tuple(IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
LOOPBACKS = IPv4Network("10.255.0.0/24")


def plan_bundle(project_id: str, revision: int, document: TopologyDocument):
    graph = nx.Graph()
    graph.add_nodes_from(device.id for device in document.nodes)
    graph.add_edges_from((link.source, link.target) for link in document.links)
    blockers = []
    if not 3 <= len(document.nodes) <= 5 or len(document.links) > 6:
        blockers.append("A first lab bundle requires 3–5 routers and at most 6 links. The analysis canvas supports larger designs.")
    if any(device.kind != "router" for device in document.nodes):
        blockers.append("Traffic endpoint deployment requires a separately verified workload runtime.")
    if graph and not nx.is_connected(graph):
        blockers.append("Connect every router before preparing the bundle.")
    for link in document.links:
        if link.reverse_cost is None:
            blockers.append(f"{link.id} needs both directions for an OSPF adjacency.")
        if not all(re.fullmatch(r"eth[1-9][0-9]{0,2}", p) for p in (link.source_port, link.target_port)):
            blockers.append(f"{link.id} needs data interfaces eth1–eth999. eth0 is reserved for management.")
        subnet = link.source_ip.network if link.source_ip else None
        if subnet is None or subnet.prefixlen not in (30, 31) or not any(subnet.subnet_of(net) for net in PRIVATE_NETWORKS):
            blockers.append(f"{link.id} needs a private IPv4 /30 or /31. Use the addressing assistant on unaddressed links.")
        elif subnet.overlaps(LOOPBACKS):
            blockers.append(f"{link.id} overlaps 10.255.0.0/24, reserved for router loopbacks.")

    limits = []
    if any(link.capacity_mbps is not None or link.reverse_capacity_mbps is not None for link in document.links):
        limits.append("Configured capacities are recorded in the saved design. Launching this topology alone would not shape traffic.")
    if document.demands:
        limits.append("Traffic demands are recorded in the saved design. This bundle does not start workloads.")
    plan = {"project_id": project_id, "revision": revision, "router_count": len(document.nodes),
            "link_count": len(document.links), "blockers": blockers, "limits": limits,
            "status": "blocked" if blockers else "ready_for_offline_review"}
    if blockers:
        return plan, {}

    names = {device.id: f"r{index}" for index, device in enumerate(document.nodes, 1)}
    lab_name = f"it-{project_id.replace('-', '')}-v{revision}"
    loopbacks = {router: f"10.255.0.{index}" for index, router in enumerate(names.values(), 1)}
    interfaces = {router: [] for router in names.values()}
    links = []
    for link in document.links:
        source, target = names[link.source], names[link.target]
        interfaces[source].append((link.source_port, link.source_ip, link.cost))
        interfaces[target].append((link.target_port, link.target_ip, link.reverse_cost))
        links.append({"endpoints": [f"{source}:{link.source_port}", f"{target}:{link.target_port}"],
                      "vars": {"link_id": link.id}})

    management = {"network": lab_name + "-mgmt", "ipv4-subnet": "auto", "ipv6-subnet": "auto"}
    topology = {"name": lab_name, "mgmt": management, "topology": {"defaults": {"kind": "linux", "image": IMAGE},
                "nodes": {router: {"binds": [f"frr/configs/{router}.conf:/etc/frr/frr.conf:ro"]}
                          for router in names.values()}, "links": links}}
    errors = validate_topology(topology)
    if errors:
        return plan | {"status": "blocked", "blockers": errors}, {}

    files = {"topology.clab.yml": yaml.safe_dump(topology, sort_keys=False),
             "design.json": document.model_dump_json(indent=2) + "\n"}
    for router, router_id in loopbacks.items():
        config = ["frr version 10.2.1", "frr defaults traditional", f"hostname {router}", "!",
                  "interface lo", " ip ospf passive", f" ip address {router_id}/32", " ip ospf area 0.0.0.0", "!"]
        for port, address, cost in sorted(interfaces[router]):
            config += [f"interface {port}", f" ip address {address}", " ip ospf area 0.0.0.0",
                       f" ip ospf cost {cost}", "!"]
        config += ["router ospf", f" ospf router-id {router_id}", "!", "line vty", "!"]
        files[f"frr/configs/{router}.conf"] = "\n".join(config) + "\n"

    plan.update(lab_name=lab_name, image=IMAGE, expected_adjacencies=2 * len(links))
    manifest = plan | {"format": "impacttwin.lab-bundle.v1", "device_mapping": names, "loopbacks": loopbacks,
                       "deployment_verified": False,
                       "sha256": {name: sha256(value.encode("utf-8")).hexdigest() for name, value in files.items()}}
    files["manifest.json"] = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    return plan, files


def bundle_zip(files):
    output = BytesIO()
    with ZipFile(output, mode="w") as archive:
        for path, content in sorted(files.items()):
            archive.writestr(ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0)), content, compress_type=ZIP_DEFLATED)
    return output.getvalue()
