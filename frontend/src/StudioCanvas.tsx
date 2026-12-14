import { useEffect, useMemo, useState } from 'react';
import { Maximize2 } from 'lucide-react';
import {
  ReactFlow, Background, Controls, MiniMap, MarkerType, Handle, Position,
  type Node, type Edge, type NodeProps, type OnNodesChange, type ReactFlowInstance,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import type { NetworkDocument, Selection, Route } from './studioTypes';
import { DeviceGlyph, organizedPositions, networkRegions, adjacency, type LayoutMode } from './NetworkLayout';

type CanvasNode = Node<{ name: string; kind: 'router' | 'endpoint'; endpoint: boolean; explicit: boolean; packet: boolean; compact: boolean }, 'networkDevice'>;
type Overlay = 'topology' | 'cost' | 'capacity' | 'load';
const pairKey = (a: string, b: string) => a + ':' + b;

function NetworkDevice({ data }: NodeProps<CanvasNode>) {
  return <div className={'studio-device rv-device ' + (data.compact ? 'rv-device-compact ' : '') +  + data.kind + (data.endpoint ? ' path-device' : '') + (data.packet ? ' packet-device' : '')}>
    <Handle type="target" position={Position.Left}/>
    <DeviceGlyph kind={data.kind} size={data.compact ? 26 : 42}/><b title={data.name}>{data.explicit ? 'R'+data.name : data.name}</b>
    <Handle type="source" position={Position.Right}/>
  </div>;
}
const nodeTypes = { networkDevice: NetworkDevice };

export default function StudioCanvas({ document, selection, readonly, connect, select, move, route, loads, focus, journey }: {
  document: NetworkDocument; selection: Selection; readonly: boolean;
  connect: (a: string, b: string) => void; select: (value: Selection) => void;
  move: (points: { id: string; x: number; y: number }[]) => void; route?: Route;
  loads?: { source: string; destination: string; offered_load_ratio: number | null }[];
  focus?: string;
  journey?: { current: string; next?: string };
}) {
  const explicit = document.format === 'impacttwin.gnnet.v1';
  const [overlay, setOverlay] = useState<Overlay>(explicit ? 'topology' : 'cost');
  const [layout,setLayout]=useState<LayoutMode>(readonly&&explicit?'organized':'original');
  const [dark,setDark]=useState(false);
  const [scope,setScope]=useState('all');
  const positions=useMemo(()=>layout==='organized'?organizedPositions(document):new Map(document.nodes.map(n=>[n.id,{x:n.x,y:n.y}])),[document.nodes,document.links,layout]);
  const regions=useMemo(()=>networkRegions(document),[document.nodes,document.links]);
  const neighbors=useMemo(()=>adjacency(document),[document.nodes,document.links]);
  const visible=useMemo(()=>{
    if(!readonly||scope==='all')return new Set(document.nodes.map(n=>n.id));
    if(scope==='neighborhood'&&selection?.kind==='device')return new Set([selection.id,...(neighbors.get(selection.id)??[])]);
    if(scope==='route'&&route)return new Set([route.source,route.destination,...route.edges.flat()]);
    return new Set(regions.find(r=>r.id===scope)?.members??document.nodes.map(n=>n.id));
  },[document.nodes,scope,selection,neighbors,regions,route,readonly]);
  const [instance, setInstance] = useState<ReactFlowInstance<CanvasNode, Edge>>();
  const [nodes, setNodes] = useState<CanvasNode[]>([]);
  const [expanded, setExpanded] = useState(false);
  const [selectionCount, setSelectionCount] = useState(0);
  const originals = useMemo<CanvasNode[]>(() => document.nodes.filter(node=>visible.has(node.id)).map((node) => ({
    id: node.id, type: 'networkDevice', position: positions.get(node.id) ?? { x: node.x, y: node.y },
    selected: selection?.kind === 'device' && selection.id === node.id,
    ariaLabel: node.name + ', ' + node.kind + (node.id === journey?.current ? ', current packet position' : ''),
    data: { name: node.name, kind: node.kind, explicit, endpoint: route?.source === node.id || route?.destination === node.id,
      packet: journey?.current === node.id, compact: document.nodes.length>100 },
  })), [document.nodes, selection, route?.source, route?.destination, explicit, journey?.current,positions,visible]);
  useEffect(() => setNodes(originals), [originals]);
  useEffect(()=>{if(!instance)return;const frame=requestAnimationFrame(()=>{void instance.fitView({padding:.15,maxZoom:1.15});});return()=>cancelAnimationFrame(frame)},[instance,layout,scope]);
  useEffect(()=>{if(!readonly){setLayout('original');setScope('all')}},[readonly]);
  useEffect(() => {
    const node = focus && instance?.getNode(focus);
    if (node) void instance?.fitView({ nodes: [node], maxZoom: 1.35, padding: .6 });
  }, [focus, instance]);
  useEffect(() => {
    if (!expanded) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setExpanded(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [expanded]);
  const pathArcs = new Set(route?.edges.map(([a, b]) => pairKey(a, b)) ?? []);
  const ratios = new Map(loads?.map((l) => [pairKey(l.source, l.destination), l.offered_load_ratio]));
  const labels = new Map(document.nodes.map((node) => [node.id, node.name]));
  const edges: Edge[] = document.links.filter(link=>visible.has(link.source)&&visible.has(link.target)).map((link) => {
    const active = pathArcs.has(pairKey(link.source, link.target)) || pathArcs.has(pairKey(link.target, link.source));
    const next = journey?.next && ((link.source === journey.current && link.target === journey.next)
      || (link.target === journey.current && link.source === journey.next));
    const selected = selection?.kind === 'link' && link.id === selection.id;
    const ratio = ratios.get(pairKey(link.source, link.target));
    const reverseRatio = ratios.get(pairKey(link.target, link.source));
    const asPercent = (value?: number | null) => value == null ? '?' : Math.round(value * 100) + '%';
    const bidirectional = 'forward' in link ? link.reverse != null : link.reverse_cost != null;
    const directions = (outbound: string, inbound: string) => outbound + (bidirectional ? ' / ' + inbound : '');
    const capacity = 'forward' in link ? directions(String(link.forward.bandwidth), String(link.reverse?.bandwidth ?? '?')) + ' GNNet units' :
      directions(String(link.capacity_mbps ?? '?'), String(link.reverse_capacity_mbps ?? '?')) + ' Mb/s';
    const label = overlay === 'cost' && 'cost' in link ? 'Cost ' + directions(String(link.cost), String(link.reverse_cost)) :
      overlay === 'capacity' ? capacity :
      directions(asPercent(ratio), asPercent(reverseRatio)) + ' offered';
    const overloaded = overlay === 'load' && ((ratio ?? 0) >= 1 || (reverseRatio ?? 0) >= 1);
    const color = next || selected || active ? (dark?'#EDBC76':'#B57919') : overloaded ? (dark?'#F18C78':'#B64A35') : dark?'#86A894':'#71887B';
    return { id: link.id, source: link.source, target: link.target, type: 'straight', selected,
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
      ...(bidirectional ? { markerStart: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 } } : {}),
      label: overlay!=='topology'&&(selected || (active && !explicit) || document.links.length<=12) ? label : undefined,
      labelStyle: { fill: '#283b44', fontSize: 11 }, labelBgStyle: { fill: '#fff', fillOpacity: .92 },
      style: { stroke: color, strokeWidth: next ? 4.5 : active || selected || overloaded ? 3 : 1.5, opacity: route?.edges.length && !active && !selected ? .25 : 1 },
      ariaLabel: (labels.get(link.source) ?? link.source) + ' to ' +
        (labels.get(link.target) ?? link.target) + ', ' + label };
  });
  const changes: OnNodesChange<CanvasNode> = (updates) => {
    setNodes((current) => updates.applyTo(current));
    const keys = updates.getByType('position').flatMap((change) => change.position && change.dragging === undefined
      ? [{ id: change.id, x: change.position.x, y: change.position.y }] : []);
    if (keys.length) move(keys);
  };
  return <section className={'studio-canvas rv-engineering-canvas ' + (dark?'rv-canvas-dark ':'rv-canvas-light ') + (explicit ? ' studio-gnnet' : '') + (expanded ? ' studio-expanded' : '')}
    aria-label="Topology canvas">
    <div className="studio-canvas-bar">
      <div><strong>Topology</strong><small>{document.nodes.length} devices · {document.links.length} {document.links.length === 1 ? 'connection' : 'connections'}
        {selectionCount > 1 ? ' · ' + selectionCount + ' selected' : ''}</small></div>
      {readonly&&<><label className="studio-overlay">Layout <select value={layout} onChange={e=>setLayout(e.target.value as LayoutMode)}><option value="organized">Organized</option><option value="original">Original</option></select></label><label className="studio-overlay">Focus <select value={scope} onChange={e=>setScope(e.target.value)}><option value="all">Full network</option><option value="neighborhood" disabled={selection?.kind!=='device'}>Selected neighborhood</option><option value="route" disabled={!route}>Selected route</option>{regions.map(r=><option key={r.id} value={r.id}>Region {r.id} · {r.members.length} devices</option>)}</select></label></>}
      <button className="control" onClick={()=>setDark(v=>!v)}>{dark?'Light canvas':'Dark canvas'}</button>
      <label className="studio-overlay">Overlay <select value={overlay} onChange={(e) => setOverlay(e.target.value as Overlay)}>
        <option value="topology">Topology only</option>{!explicit && <option value="cost">Routing cost</option>}<option value="capacity">Capacity</option><option value="load">Offered load</option>
      </select></label>
      <button className="control" type="button" onClick={() => setExpanded(!expanded)} aria-pressed={expanded}>
        <Maximize2 size={15}/>{expanded ? 'Exit expanded view' : 'Expand canvas'}
      </button>
    </div>
    <div className="studio-flow">
      <ReactFlow<CanvasNode, Edge> nodes={nodes} edges={edges} nodeTypes={nodeTypes} onInit={setInstance}
        aria-label="Network graph" onNodesChange={changes} onEdgesChange={() => {}}
        onNodeClick={(_, node) => select({ kind: 'device', id: node.id })}
        onEdgeClick={(_, edge) => select({ kind: 'link', id: edge.id })}
        onPaneClick={() => select(null)}
        onSelectionChange={({ nodes: list, edges: lines }) => setSelectionCount(list.length + lines.length)}
        onConnect={({ source, target }) => { if (source && target) connect(source, target); }}
        onNodeDragStop={(_, node, moved) => move((moved.length ? moved : [node]).map((item) => ({ id: item.id, x: item.position.x, y: item.position.y })))}
        nodesDraggable={!readonly} nodesConnectable={!readonly} deleteKeyCode={null}
        fitView fitViewOptions={{ padding: .24, maxZoom: 1.15 }} minZoom={.08} maxZoom={2.5} onlyRenderVisibleElements>
        <Background gap={22} color={dark?'#456956':'#C4D1C2'}/>
        <Controls showInteractive={false}/>
        <MiniMap style={{ width: 132, height: 86 }} pannable zoomable nodeColor="#9bbeb6"/>
      </ReactFlow>
      {!nodes.length && <p className="studio-empty-canvas">Add a device or start with a template to build your network.</p>}
    </div>
    <p className="studio-legend">{visible.size!==document.nodes.length&&<>Showing {visible.size} of {document.nodes.length} devices. Links outside this focus are hidden. </>}{explicit ? 'Amber marks the selected route or connection. Rust flags configured offered load at or above capacity when the load overlay is enabled. Regions are connectivity-based display groups, not physical sites.' :
      'Arrows show allowed directions. Amber marks the calculated route. Labels show outgoing / reverse values. ? means unknown.'}</p>
  </section>;
}
