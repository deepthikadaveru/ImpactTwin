from impacttwin.services.topology import load_topology,graph_from_config,validate_topology
def test_topology_connected():
 c=load_topology();assert validate_topology(c)==[];g=graph_from_config(c);assert g.number_of_nodes()==5 and g.number_of_edges()==6
def test_redundant_links():
 g=graph_from_config(load_topology());assert g.has_edge('r2','r4') and g.has_edge('r3','r4')
