from pathlib import Path
import networkx as nx,yaml
PATH=Path(__file__).resolve().parents[3]/"lab"/"topology.clab.yml"
def load_topology():
    with PATH.open(encoding="utf-8") as f:return yaml.safe_load(f)
def graph_from_config(cfg):
    g=nx.Graph()
    for n,a in cfg.get("topology",{}).get("nodes",{}).items():g.add_node(n,**a)
    for i,l in enumerate(cfg.get("topology",{}).get("links",[])):
        ep=l.get("endpoints",[])
        if len(ep)==2:g.add_edge(ep[0].split(":")[0],ep[1].split(":")[0],link_id=l.get("vars",{}).get("link_id",f"link-{i+1}"))
    return g
def validate_topology(cfg):
    nodes=cfg.get("topology",{}).get("nodes",{});links=cfg.get("topology",{}).get("links",[])
    if not isinstance(nodes,dict) or len(nodes)<3:return ["At least three nodes are required."]
    g=graph_from_config(cfg); errors=[]
    for i,l in enumerate(links):
        if len(l.get("endpoints",[]))!=2:errors.append(f"Link {i} must have two endpoints.")
    if not nx.is_connected(g):errors.append("Topology graph is disconnected.")
    return errors
