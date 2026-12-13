import { useEffect, useMemo, useState } from 'react';
import { Maximize2 } from 'lucide-react';
import {
  ReactFlow, Background, Controls, MiniMap, MarkerType, Handle, Position,
  type Node, type Edge, type NodeProps, type OnNodesChange, type ReactFlowInstance,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import type { NetworkDocument, Selection, Route } from './studioTypes';

type CanvasNode = Node<{ name: string; kind: 'router' | 'endpoint'; endpoint: boolean; explicit: boolean; packet: boolean }, 'networkDevice'>;
type Overlay = 'cost' | 'capacity' | 'load';
const pairKey = (a: string, b: string) => a + ':' + b;

function NetworkDevice({ data }: NodeProps<CanvasNode>) {
  return <div className={'studio-device ' + data.kind + (data.endpoint ? ' path-device' : '') + (data.packet ? ' packet-device' : '')}>
    <Handle type="target" position={Position.Left}/>
    {!data.explicit && <span>{data.kind === 'router' ? 'RTR' : 'END'}</span>}<b>{data.name}</b>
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
  const [overlay, setOverlay] = useState<Overlay>(explicit ? 'load' : 'cost');
  const [instance, setInstance] = useState<ReactFlowInstance<CanvasNode, Edge>>();
  const [nodes, setNodes] = useState<CanvasNode[]>([]);
  const [expanded, setExpanded] = useState(false);
  const [selectionCount, setSelectionCount] = useState(0);
  const originals = useMemo<CanvasNode[]>(() => document.nodes.map((node) => ({
    id: node.id, type: 'networkDevice', position: { x: node.x, y: node.y },
    selected: selection?.kind === 'device' && selection.id === node.id,
    ariaLabel: node.name + ', ' + node.kind + (node.id === journey?.current ? ', current packet position' : ''),
    data: { name: node.name, kind: node.kind, explicit, endpoint: route?.source === node.id || route?.destination === node.id,
      packet: journey?.current === node.id },
  })), [document.nodes, selection, route?.source, route?.destination, explicit, journey?.current]);
  useEffect(() => setNodes(originals), [originals]);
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
  const edges: Edge[] = document.links.map((link) => {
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
    const color = next ? '#edbc76' : selected ? '#edbc76' : active ? '#b6dcb7' : overloaded ? '#e3a17d' : '#789781';
    return { id: link.id, source: link.source, target: link.target, type: 'straight', selected,
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
      ...(bidirectional ? { markerStart: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 } } : {}),
      label: document.links.length <= 36 || selected || (active && !explicit) ? label : undefined,
      labelStyle: { fill: '#283b44', fontSize: 11 }, labelBgStyle: { fill: '#fff', fillOpacity: .92 },
      style: { stroke: color, strokeWidth: next ? 4.5 : active || selected ? 3 : 1.7 },
      ariaLabel: (labels.get(link.source) ?? link.source) + ' to ' +
        (labels.get(link.target) ?? link.target) + ', ' + label };
  });
  const changes: OnNodesChange<CanvasNode> = (updates) => {
    setNodes((current) => updates.applyTo(current));
    const keys = updates.getByType('position').flatMap((change) => change.position && change.dragging === undefined
      ? [{ id: change.id, x: change.position.x, y: change.position.y }] : []);
    if (keys.length) move(keys);
  };
  return <section className={'studio-canvas' + (explicit ? ' studio-gnnet' : '') + (expanded ? ' studio-expanded' : '')}
    aria-label="Topology canvas">
    <div className="studio-canvas-bar">
      <div><strong>Topology</strong><small>{document.nodes.length} devices · {document.links.length} {document.links.length === 1 ? 'connection' : 'connections'}
        {selectionCount > 1 ? ' · ' + selectionCount + ' selected' : ''}</small></div>
      <label className="studio-overlay">Overlay <select value={overlay} onChange={(e) => setOverlay(e.target.value as Overlay)}>
        {!explicit && <option value="cost">Routing cost</option>}<option value="capacity">Capacity</option><option value="load">Offered load</option>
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
        <Background gap={19} color="#456956"/>
        <Controls showInteractive={false}/>
        <MiniMap style={{ width: 132, height: 86 }} pannable zoomable nodeColor="#9bbeb6"/>
      </ReactFlow>
      {!nodes.length && <p className="studio-empty-canvas">Add a device or start with a template to build your network.</p>}
    </div>
    <p className="studio-legend">{explicit ? 'Mint marks the archived route. Amber marks the current router and next hop. Copper flags a link offered at least its capacity.' :
      'Arrows show allowed directions. Mint marks the calculated route. Labels show outgoing / reverse values. ? means unknown.'}</p>
  </section>;
}
