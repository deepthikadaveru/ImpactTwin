import tarfile
import runpy
import pytest
import numpy as np
from impacttwin.gnn.gnnet import _scenario_load, _capacity_features
from pathlib import Path
import networkx as nx
from impacttwin.gnn.gnnet import iter_gnnet_records, convert_to_jsonl, _read_route_file, _traffic_values, _parse_gml
from impacttwin.gnn.gnnet_cache import read_scenario_cache, write_scenario_cache
from impacttwin.gnn.gnnet_audit import _traffic_audit, iter_archive

def test_streams_gnnet_archive_without_extracting(tmp_path):
    root=tmp_path/'data'; split=root/'gnnet-ch21-dataset-train'; size=split/'3'
    (size/'graphs').mkdir(parents=True); (size/'routings').mkdir()
    g=nx.Graph(); g.add_nodes_from([0,1,2]); g.add_edges_from([(0,1),(1,2)],bandwidth=100.0)
    nx.write_gml(g,size/'graphs'/'graph-3-0-1.txt')
    # Official routing files list one route per source-destination pair.
    (size/'routings'/'route.txt').write_text('0;1\n0;1;2\n1;0\n1;2\n2;1;0\n2;1\n',encoding='utf-8')
    inner=tmp_path/'archive'; inner.mkdir()
    (inner/'input_files.txt').write_text('0;graph-3-0-1.txt;route.txt\n',encoding='utf-8')
    (inner/'traffic.txt').write_text('100|0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,0,0,0,0,0,0,0,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,1,2,0,0,1000,300,1700,0;0,0,0,0,0,0,0,0,0\n',encoding='utf-8')
    metrics=[]
    for i in range(9): metrics.append('1,1,0,%.2f,0,0,0,0,0,0,0' % (i+1))
    (inner/'simulationResults.txt').write_text('10,0,2|'+ ';'.join(metrics)+'\n',encoding='utf-8')
    (inner/'stability.txt').write_text('1;0.0009;OK;\n',encoding='utf-8')
    (inner/'linkUsage.txt').write_text('-1\n',encoding='utf-8')
    with tarfile.open(size/'results_3_0_0.tar.gz','w:gz') as tf:
        for name in ['input_files.txt','traffic.txt','simulationResults.txt','stability.txt','linkUsage.txt']:
            tf.add(inner/name,arcname='results_3_0_0/'+name)
    records=list(iter_gnnet_records(root,'train',max_records=10))
    assert len(records)==6
    assert [(r['source'],r['destination'],r['route'],r['target']) for r in records] == [(0,1,[0,1],2.0),(0,2,[0,1,2],3.0),(1,0,[1,0],4.0),(1,2,[1,2],6.0),(2,0,[2,1,0],7.0),(2,1,[2,1],8.0)]
    assert records[0]['target_name']=='mean_path_delay'
    assert records[0]['data_origin']=='gnnet_omnetpp_simulation'
    assert len(records[0]['x'])==3 and len(records[0]['x'][0])==8
    assert len(records[0]['edge_index'])==2
    out=tmp_path/'records.jsonl'
    count=convert_to_jsonl(root,'train',out,max_records=2)
    assert count==2 and len(out.read_text().splitlines())==2

    enriched=list(iter_gnnet_records(root,'train',max_records=10,capacity_features=True))
    assert len(enriched)==len(records)
    for basic, extended in zip(records,enriched):
        assert extended['target']==basic['target']
        assert len(extended['x'][0])==18
        np.testing.assert_allclose(np.asarray(extended['x'])[:,:8],basic['x'])

    # Preserve the same sample in the official nested split layout.
    import shutil
    for split_name, setting in [('validation','ch21-val-setting-1'),('test-with-labels','ch21-test-with-labels-setting-1'),('test','ch21-test-setting-1')]:
        destination=root/f'gnnet-ch21-dataset-{split_name}'/setting/'3'
        shutil.copytree(size,destination)
        nested=list(iter_gnnet_records(root,split_name,max_records=10))
        assert len(nested)==6
        assert all(row['split']==split_name for row in nested)
        assert nested[0]['target']==(None if split_name=='test' else 2.0)


def test_directed_gml_preserved(tmp_path):
    g=nx.MultiDiGraph()
    g.add_edge(0,1,bandwidth=25000.0)
    path=tmp_path/'graph.txt'
    nx.write_gml(g,path)
    parsed=_parse_gml(path)
    assert parsed.is_directed() and parsed.is_multigraph()
    assert parsed[0][1][0]['bandwidth']==25000.0
    assert not parsed.has_edge(1,0)


def test_scenario_status_and_bandwidth_override(tmp_path):
    size = tmp_path / 'gnnet-ch21-dataset-train' / '2'
    for folder in ('graphs', 'routings', 'links_bw'):
        (size / folder).mkdir(parents=True)
    graph = nx.MultiDiGraph()
    graph.add_edge(0, 1, bandwidth=100)
    nx.write_gml(graph, size / 'graphs' / 'graph.txt')
    (size / 'routings' / 'route.txt').write_text('0;1\n')
    (size / 'links_bw' / 'override.txt').write_text('0;1;50\n')

    inactive = '-1,0,-1,0,0'
    traffic = f'100|{inactive};0,40,0.04,10,2,1000,300,1700,0;{inactive};{inactive}\n'
    members = {
        'input_files.txt': '0;graph.txt;route.txt\n1;graph.txt;route.txt;override.txt\n2;graph.txt;route.txt\n',
        'stability.txt': '1;0.1;FAILED;\n1;0.0009;OK;\n1;0.0009;OK;\n',
        'traffic.txt': traffic * 3,
        'simulationResults.txt': ''.join(
            f'10,0,2|0,0,0,-1,0,0,0,0,0,0,0;1,1,0,{delay},0,0,0,0,0,0,0;'
            '0,0,0,-1,0,0,0,0,0,0,0;0,0,0,-1,0,0,0,0,0,0,0\n'
            for delay in (9, 2, 3)
        ),
    }
    with tarfile.open(size / 'results_2_0_2.tar.gz', 'w:gz') as archive:
        for name, content in members.items():
            path = tmp_path / name
            path.write_text(content, encoding='utf-8')
            archive.add(path, arcname=name)

    records = list(iter_gnnet_records(tmp_path, capacity_features=True))
    assert [(row['sample_id'].split(':')[3], row['target']) for row in records] == [('1', 2), ('2', 3)]
    np.testing.assert_allclose([row['x'][0][15:17] for row in records], [[50, 0.8], [100, 0.4]])
    audit = list(iter_archive(size / 'results_2_0_2.tar.gz', size.parent))
    assert audit[0][0]['status'] == 'FAILED' and audit[0][1] is None
    for (metadata, paths), row in zip(audit[1:], records, strict=True):
        assert metadata['eligible'] == 1
        assert paths['index'].tolist() == [1]
        assert paths['delay'].tolist() == [row['target']]
        np.testing.assert_allclose([paths['bottleneck'][0], paths['load_ratio'][0]], row['x'][0][15:17])
    manifest = {'2/results_2_0_2.tar.gz': {2: ('2', [1])}}
    assert list(iter_gnnet_records(tmp_path, max_records=1, capacity_features=True,
                                  path_manifest=manifest)) == records[1:]
    with pytest.raises(ValueError, match='Ineligible GNNet manifest path'):
        list(iter_gnnet_records(tmp_path, path_manifest={'2/results_2_0_2.tar.gz': {2: ('2', [0])}}))

    options = dict(capacity_features=True, sample_seed=20261209, paths_per_scenario=1)
    sampled = list(iter_gnnet_records(tmp_path, max_records=1, **options))
    assert len(sampled) == 1 and sampled[0] in records
    assert list(iter_gnnet_records(tmp_path, max_records=1, **options)) == sampled
    cache = tmp_path / 'sample.jsonl.gz'
    write_scenario_cache(cache, records)
    assert list(read_scenario_cache(cache)) == records

    (size / 'results_2_3_5.tar.gz').write_bytes((size / 'results_2_0_2.tar.gz').read_bytes())
    nested_small = list(iter_gnnet_records(tmp_path, max_records=1, **options))
    widened = list(iter_gnnet_records(tmp_path, max_records=2, archives_per_stratum=2, **options))
    assert len({row['sample_id'].split(':')[2] for row in widened}) == 2
    assert nested_small[0] in widened
    assert widened == list(iter_gnnet_records(tmp_path, max_records=2, archives_per_stratum=2, **options))
    with pytest.raises(ValueError, match='cover all sampled strata'):
        list(iter_gnnet_records(tmp_path, max_records=1, archives_per_stratum=2, **options))


def test_route_index_ignores_line_order(tmp_path):
    path=tmp_path/'routes.txt'
    path.write_text('2;1;0\n0;1;2\n')
    assert _read_route_file(path,3)=={(2,0):[2,1,0],(0,2):[0,1,2]}


def test_invalid_matrix_size():
    with pytest.raises(ValueError,match='Expected 9 matrix entries'):
        _traffic_values('100|-1,0,-1,0,0',9)


def test_audit_traffic_matches_reference_for_adjacent_inactive_and_variable_distributions():
    inactive = '-1,0,-1,0,0'
    for entry in ('0,20,0.02,10,2,1000,300,1700,0', '1,60,0.06,2,1000,300,1700,0'):
        line = f'100|{inactive};{inactive};{entry};{inactive}'
        intensity, rate, packet, arrival, packet_distribution = _traffic_audit(line, 4)
        assert intensity == 100
        np.testing.assert_array_equal(np.column_stack((rate, packet)), _traffic_values(line, 4))
        assert arrival.tolist() == [-1, -1, int(entry[0]), -1]
        assert packet_distribution.tolist() == [-1, -1, 2, -1]


def test_coverage_order_does_not_duplicate_routes_in_the_same_joint_cell():
    script = Path(__file__).resolve().parents[2] / 'scripts' / 'sample_gnnet_coverage.py'
    coverage_order = runpy.run_path(str(script))['coverage_order']
    rows = [
        {'id': str(i), 'structure': 's1', 'routing': f'r{i}', 'intensity': 10,
         'mean_hops': 4, 'min_capacity': 100, 'max_load_ratio': 0.9}
        for i in range(4)
    ]
    cuts = {'intensity': [], 'mean_hops': [], 'min_capacity': []}
    order = list(coverage_order(rows, 1, cuts))
    assert sorted(row['id'] for row in order) == ['0', '1', '2', '3']
    assert order == list(coverage_order(rows, 1, cuts))


@pytest.mark.parametrize('entry', [
    '0,bad,2,0,2,1000,300,1700,0',
    '0,1,2,0,2',
    '0,1,2,0,2,nan,300,1700,0',
    '0,inf,2,0,2,1000,300,1700,0',
    '0,1,2,0,2,0,300,1700,0',
    '9,1,2,0,2,1000,300,1700,0',
    '0,1,2,0,9,1000,300,1700,0',
    '0,1,2,0,2,1000,300,1700,0:0,1,2,0,2,1000,300,1700,0',
])
def test_malformed_active_traffic_raises(entry):
    with pytest.raises(ValueError, match='Invalid traffic matrix entry 1'):
        _traffic_values(f'100|-1,0,-1,0,0;{entry}', 2)


def test_packet_size_follows_time_distribution_parameters():
    assert _traffic_values('100|-1,0,-1,0,0;1,60,0.06,2,1000,300,1700,0', 2) == [
        (0.0, 0.0), (60.0, 1000.0),
    ]


def test_capacity_features_shared_link():
    g=nx.DiGraph()
    g.add_edge(0,1,bandwidth=100.0)
    g.add_edge(1,2,bandwidth=200.0)
    g.add_edge(1,0,bandwidth=50.0)
    routes={(0,1):[0,1],(0,2):[0,1,2],(1,0):[1,0]}
    traffic=[(0.0,0.0)]*9
    traffic[1]=(40.0,1000.0)
    traffic[2]=(80.0,1000.0)
    traffic[3]=(10.0,1000.0)
    capacity,load,node=_scenario_load(g,routes,traffic)
    assert load=={(0,1):120.0,(1,2):80.0,(1,0):10.0}
    np.testing.assert_allclose(node[0],[1,1,50,100,10,120,1.2])
    np.testing.assert_allclose(node[1],[1,2,100,250,120,90,0.4])
    features=_capacity_features([0,1,2],(capacity,load,node))
    np.testing.assert_allclose(features[:,7],[100,100,100])
    np.testing.assert_allclose(features[:,8],[1.2,1.2,1.2])
    np.testing.assert_allclose(features[:,9],[0,0.5,1])
    np.testing.assert_allclose(_capacity_features([0,1],(capacity,load,node))[:,9],[0,1,-1])


def test_capacity_features_reject_ambiguous_parallel_links():
    g=nx.MultiDiGraph()
    g.add_edge(0,1,bandwidth=100.0)
    g.add_edge(0,1,bandwidth=200.0)
    with pytest.raises(ValueError,match='Ambiguous parallel link'):
        _scenario_load(g,{},[(0.0,0.0)]*4)
