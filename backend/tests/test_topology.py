from impacttwin.services.topology import load_topology,graph_from_config,validate_topology
def test_topology_connected():
 c=load_topology();assert validate_topology(c)==[];g=graph_from_config(c);assert g.number_of_nodes()==5 and g.number_of_edges()==6
def test_redundant_links():
 g=graph_from_config(load_topology());assert g.has_edge('r2','r4') and g.has_edge('r3','r4')
from impacttwin.schemas import NetworkState
from impacttwin.services.exact_network import compare_networks


def test_directed_change_reports_ecmp_ambiguity_and_unique_load():
    links = [{"source": a, "destination": b, "cost": 1, "capacity": 10}
             for a, b in [("s", "a"), ("a", "t"), ("s", "b"), ("b", "t")]]
    def state(arcs):
        return NetworkState(nodes=["s", "a", "b", "t"], links=arcs,
                            flows=[{"source": "s", "destination": "t", "demand": 5},
                                   {"source": "t", "destination": "s", "demand": 5}])
    result = compare_networks(state(links), state(links[:2]))
    assert result["baseline"]["flows"][0]["ecmp"]
    assert all(link["offered_load_ratio"] is None for link in result["baseline"]["links"])
    assert not result["baseline"]["flows"][1]["reachable"]
    assert result["proposed"]["flows"][0]["bottleneck_capacity"] == 10
    assert [link["offered_load_ratio"] for link in result["proposed"]["links"]] == [.5, .5]
    assert result["affected_flow_pairs"] == [("s", "t")]
