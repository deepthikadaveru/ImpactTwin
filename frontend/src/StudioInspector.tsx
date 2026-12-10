import type { Connection, Demand, Device, Selection, StudioDocument } from './studioTypes';

type Props = {
  document: StudioDocument; selection: Selection; readonly: boolean;
  change: (next: StudioDocument) => void; select: (selection: Selection) => void;
  chooseEndpoint: (id: string, origin: boolean) => void;
};

const nullable = (value: string) => value === '' ? null : Number(value);

export default function StudioInspector({ document, selection, readonly, change, select, chooseEndpoint }: Props) {
  const device = selection?.kind === 'device' ? document.nodes.find((node) => node.id === selection.id) : undefined;
  const link = selection?.kind === 'link' ? document.links.find((item) => item.id === selection.id) : undefined;
  const name = (id: string) => document.nodes.find((node) => node.id === id)?.name ?? id;
  const updateDevice = (values: Partial<Device>) => {
    change({ ...document, nodes: document.nodes.map((node) => node.id === device?.id ? { ...node, ...values } : node) });
  };
  const updateLink = (values: Partial<Connection>) => {
    change({ ...document, links: document.links.map((item) => item.id === link?.id ? { ...item, ...values } : item) });
  };
  const removeDevice = (id: string) => {
    change({ ...document, nodes: document.nodes.filter((node) => node.id !== id),
      links: document.links.filter((item) => item.source !== id && item.target !== id),
      demands: document.demands.filter((item) => item.source !== id && item.target !== id) });
    select(null);
  };
  return <aside className="studio-inspector workspace-card" aria-label="Component inspector">
    <h2>Inspector</h2>
    {!device && !link && <>
      <p>Select a device or connection to see its configuration.</p>
      {!!document.nodes.length && <><label htmlFor="inspect-device">Choose a device</label>
        <select id="inspect-device" value="" onChange={(e) => select({ kind: 'device', id: e.target.value })}>
          <option value="" disabled>Select device</option>{document.nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}
        </select></>}
      {!!document.links.length && <><label htmlFor="inspect-link">Choose a connection</label>
        <select id="inspect-link" value="" onChange={(e) => select({ kind: 'link', id: e.target.value })}>
          <option value="" disabled>Select connection</option>{document.links.map((item) =>
            <option key={item.id} value={item.id}>{name(item.source)} → {name(item.target)}</option>)}
        </select></>}
    </>}
    {device && <>
      <h3>{device.name}</h3>
      <div className="option-group">
        <button type="button" className="control" onClick={() => chooseEndpoint(device.id, true)}>Use as route source</button>
        <button type="button" className="control" onClick={() => chooseEndpoint(device.id, false)}>Use as route destination</button>
      </div>
      <fieldset disabled={readonly}>
        <label htmlFor="device-name">Device name</label>
        <input id="device-name" type="text" maxLength={120} value={device.name} onChange={(e) => updateDevice({ name: e.target.value })}/>
        <label htmlFor="device-kind">Device role</label>
        <select id="device-kind" value={device.kind} onChange={(e) => updateDevice({ kind: e.target.value as Device['kind'] })}>
          <option value="router">OSPF router</option><option value="endpoint">Traffic endpoint</option>
        </select>
        <div className="studio-fields">
          <label>X position<input type="number" value={Math.round(device.x)} onChange={(e) => updateDevice({ x: Number(e.target.value) })}/></label>
          <label>Y position<input type="number" value={Math.round(device.y)} onChange={(e) => updateDevice({ y: Number(e.target.value) })}/></label>
        </div>
        <div className="option-group">
          <button type="button" className="control" disabled={document.nodes.length >= 120} onClick={() => {
            const id = 'n-' + crypto.randomUUID();
            const names = new Set(document.nodes.map((node) => node.name.toLowerCase()));
            let count = 2;
            const copy = device.name.slice(0, 110) + ' copy ';
            while (names.has(copy.toLowerCase() + count)) count++;
            change({ ...document, nodes: [...document.nodes, { ...device, id, name: copy + count,
              x: device.x + 90, y: device.y + 60 }] });
            select({ kind: 'device', id });
          }}>Duplicate device</button>
          <button type="button" className="control" onClick={() => removeDevice(device.id)}>Remove device</button>
        </div>
      </fieldset>
      <details className="disclosure"><summary>Connected interfaces</summary>
        {document.links.filter((edge) => edge.source === device.id || edge.target === device.id).map((edge) => {
          const outgoing = edge.source === device.id;
          return <div className="studio-interface" key={edge.id}>
            <button type="button" className="control" onClick={() => select({ kind: 'link', id: edge.id })}>
              {outgoing ? edge.source_port : edge.target_port} · {name(outgoing ? edge.target : edge.source)}
            </button><small>{(outgoing ? edge.source_ip : edge.target_ip) ?? 'Unaddressed interface'}</small>
          </div>;
        })}
      </details>
      <p className="studio-help">Device role describes this design. Installed routes and health require a linked lab deployment.</p>
    </>}
    {link && <>
      <h3>{name(link.source)} → {name(link.target)}</h3>
      <p className="studio-help">Costs choose routes. A blank capacity preserves an unknown bottleneck.</p>
      <fieldset disabled={readonly}>
        <div className="studio-fields">
          <label>Source interface<input value={link.source_port} onChange={(e) => updateLink({ source_port: e.target.value })}/></label>
          <label>Destination interface<input value={link.target_port} onChange={(e) => updateLink({ target_port: e.target.value })}/></label>
          <label>Outgoing cost<input type="number" min="1" max="65535" value={link.cost} onChange={(e) => updateLink({ cost: Number(e.target.value) })}/></label>
          <label>Capacity (Mb/s)<input type="number" min="0.000001" step="any" value={link.capacity_mbps ?? ''} placeholder="Unknown"
            onChange={(e) => updateLink({ capacity_mbps: nullable(e.target.value) })}/></label>
        </div>
        <label className="studio-check"><input type="checkbox" checked={link.reverse_cost !== null}
          onChange={(e) => updateLink(e.target.checked ? { reverse_cost: link.cost } : { reverse_cost: null, reverse_capacity_mbps: null })}/> Bidirectional</label>
        {link.reverse_cost !== null && <div className="studio-fields">
          <label>Reverse cost<input type="number" min="1" max="65535" value={link.reverse_cost} onChange={(e) => updateLink({ reverse_cost: Number(e.target.value) })}/></label>
          <label>Reverse capacity (Mb/s)<input type="number" min="0.000001" step="any" value={link.reverse_capacity_mbps ?? ''} placeholder="Unknown"
            onChange={(e) => updateLink({ reverse_capacity_mbps: nullable(e.target.value) })}/></label>
        </div>}
        <div className="studio-fields">
          <label>Source IPv4 / prefix<input value={link.source_ip ?? ''} placeholder="10.64.0.1/30" onChange={(e) => updateLink({ source_ip: e.target.value || null })}/></label>
          <label>Destination IPv4 / prefix<input value={link.target_ip ?? ''} placeholder="10.64.0.2/30" onChange={(e) => updateLink({ target_ip: e.target.value || null })}/></label>
        </div>
        <button type="button" className="control" onClick={() => {
          change({ ...document, links: document.links.filter((item) => item.id !== link.id) }); select(null);
        }}>Disconnect interfaces</button>
      </fieldset>
    </>}
  </aside>;
}

export function TrafficEditor({ document, change, readonly }: Pick<Props, 'document' | 'change' | 'readonly'>) {
  const update = (index: number, values: Partial<Demand>) => change({ ...document, demands: document.demands.map((item, i) =>
    index === i ? { ...item, ...values } : item) });
  const add = () => {
    const pair = document.nodes.flatMap((a) => document.nodes.filter((b) => a.id !== b.id).map((b) => [a.id, b.id]))
      .find(([a, b]) => !document.demands.some((d) => d.source === a && d.target === b));
    if (pair) change({ ...document, demands: [...document.demands,
      { source: pair[0], target: pair[1], mbps: 1, packet_bytes: 1200, protocol: 'UDP' }] });
  };
  return <details className="workspace-card studio-traffic"><summary>Traffic demands ({document.demands.length})</summary>
    <p>Enter offered traffic for analysis. Packet size and transport describe the planned workload and do not alter shortest-path routing.</p>
    <fieldset disabled={readonly}>
      {document.demands.map((demand, index) => <div className="demand-row" key={index}>
        <label>Source<select value={demand.source} onChange={(e) => update(index, { source: e.target.value })}>
          {document.nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}</select></label>
        <label>Destination<select value={demand.target} onChange={(e) => update(index, { target: e.target.value })}>
          {document.nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}</select></label>
        <label>Offered Mb/s<input type="number" min="0" step="any" value={demand.mbps} onChange={(e) => update(index, { mbps: Number(e.target.value) })}/></label>
        <label>Packet bytes<input type="number" min="1" max="9000" value={demand.packet_bytes}
          onChange={(e) => update(index, { packet_bytes: Number(e.target.value) })}/></label>
        <label>Protocol<select value={demand.protocol} onChange={(e) => update(index, { protocol: e.target.value as Demand['protocol'] })}>
          <option>UDP</option><option>TCP</option><option>ICMP</option>
        </select></label>
        <button type="button" className="control" onClick={() => change({ ...document, demands: document.demands.filter((_, i) => i !== index) })}>Remove demand</button>
      </div>)}
      <button type="button" className="control" onClick={add} disabled={document.demands.length >= Math.min(400, document.nodes.length * (document.nodes.length - 1))}>Add traffic demand</button>
    </fieldset>
  </details>;
}
