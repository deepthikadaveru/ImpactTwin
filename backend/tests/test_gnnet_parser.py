import tarfile
from pathlib import Path
import networkx as nx
from impacttwin.gnn.gnnet import iter_gnnet_records, convert_to_jsonl

def test_streams_gnnet_archive_without_extracting(tmp_path):
    root=tmp_path/'data'; split=root/'gnnet-ch21-dataset-train'; size=split/'3'
    (size/'graphs').mkdir(parents=True); (size/'routings').mkdir()
    g=nx.Graph(); g.add_nodes_from([0,1,2]); g.add_edges_from([(0,1),(1,2)])
    nx.write_gml(g,size/'graphs'/'graph-3-0-1.txt')
    # Official routing files list one route per source-destination pair.
    (size/'routings'/'route.txt').write_text('0\n0 1\n0 1 2\n1 0\n1\n1 2\n2 1 0\n2 1\n2\n',encoding='utf-8')
    inner=tmp_path/'archive'; inner.mkdir()
    (inner/'input_files.txt').write_text('0;graph-3-0-1.txt;route.txt\n',encoding='utf-8')
    (inner/'traffic.txt').write_text('100|0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,0,0,0,0,0,0,0,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,0,0,0,0,0,0,0,0\n',encoding='utf-8')
    metrics=[]
    for i in range(9): metrics.append('1,1,0,%.2f,0,0,0,0,0,0,0' % (i+1))
    (inner/'simulationResults.txt').write_text('10,0,2|'+ ';'.join(metrics)+'\n',encoding='utf-8')
    (inner/'stability.txt').write_text('1;OK\n',encoding='utf-8')
    (inner/'linkUsage.txt').write_text('-1\n',encoding='utf-8')
    with tarfile.open(size/'results_3_0_0.tar.gz','w:gz') as tf:
        for name in ['input_files.txt','traffic.txt','simulationResults.txt','stability.txt','linkUsage.txt']:
            tf.add(inner/name,arcname='results_3_0_0/'+name)
    records=list(iter_gnnet_records(root,'train',max_records=10))
    assert records
    assert records[0]['target_name']=='mean_path_delay'
    assert records[0]['data_origin']=='gnnet_omnetpp_simulation'
    assert len(records[0]['x'])==3 and len(records[0]['x'][0])==8
    assert len(records[0]['edge_index'])==2
    out=tmp_path/'records.jsonl'
    count=convert_to_jsonl(root,'train',out,max_records=2)
    assert count==2 and len(out.read_text().splitlines())==2
