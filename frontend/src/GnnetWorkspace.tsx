import { useEffect, useMemo, useState } from 'react';
import { api } from './api';
import StudioCanvas from './StudioCanvas';
import { projectUrl, type GnnetDocument, type Route, type Selection } from './studioTypes';

type Load = { source: string; destination: string; capacity: number; offered_rate: number;
  offered_load_ratio: number; flow_traversals: number };
type Analysis = { active_flows: number; links: Load[]; strong_components: string[][];
  physical_bridges: string[][]; physical_articulations: string[] };
type CapacityReview = { baseline: Load; proposed: Load; affected_flows: { source: string; target: string;
  before_bottleneck: number; proposed_bottleneck: number }[] };
type Estimate = { baseline: number; proposed: number; delta: number };
type Forecast = { outputs: { architecture: string; checkpoint_sha256: string; targets: Record<string, Estimate> }[] };
const targets = { delay: 'Mean delay (simulator time units)', delay_variance: 'Delay variance (squared time units)',
  drop_fraction: 'Packet loss (fraction)' };
const units = (value: number) => Number(value.toPrecision(6)).toLocaleString();
const pct = (value: number) => (value * 100).toFixed(1) + '%';
const edgeKey = (source: string, target: string) => source + ':' + target;
const stay = () => {};

export default function GnnetWorkspace({ document, project, revision, save, exportReview }: {
  document: GnnetDocument; project: string; revision: number;
  save?: (document: GnnetDocument) => void;
  exportReview: (value: unknown) => void;
}) {
  const [analysis, setAnalysis] = useState<Analysis>();
  const [error, setError] = useState('');
  const [selection, select] = useState<Selection>(null);
  const [source, setSource] = useState(document.nodes[0].id);
  const [target, setTarget] = useState(document.nodes[1].id);
  const [capacity, setCapacity] = useState('');
  const [direction, setDirection] = useState('');
  const [review, setReview] = useState<CapacityReview>();
  const [working, setWorking] = useState(false);
  const [proposedView, setProposedView] = useState(false);
  const [forecast, setForecast] = useState<Forecast>();
  const [forecastError, setForecastError] = useState('');
  const [estimating, setEstimating] = useState(false);
  const clearForecast = () => { setForecast(undefined); setForecastError(''); };
  const chooseFlow = (a: string, b: string) => { setSource(a); setTarget(b); clearForecast(); };
  useEffect(() => {
    const request = new AbortController();
    api<Analysis>(projectUrl(project) + '/gnnet-analysis?revision=' + revision, { signal: request.signal })
      .then(setAnalysis).catch((err) => { if (!request.signal.aborted) setError(err.message); });
    return () => request.abort();
  }, [project, revision]);
  const current = document.flows.find((flow) => flow.route[0] === source && flow.route.at(-1) === target);
  const arcs = useMemo(() => new Map(analysis?.links.map((link) => [edgeKey(link.source, link.destination), link])), [analysis]);
  const routeEdges = current?.route.slice(1).map((to, i): [string, string] => [current.route[i], to]) ?? [];
  const bottleneck = routeEdges.length && arcs.size ? Math.min(...routeEdges.map(([a, b]) => arcs.get(edgeKey(a, b))!.capacity)) : null;
  const route: Route | undefined = current ? { source, destination: target, reachable: true, cost: null, ecmp: false,
    edges: routeEdges, configured_demand: current.offered_rate, bottleneck_capacity: bottleneck } : undefined;
  const device = selection?.kind === 'device' ? document.nodes.find((node) => node.id === selection.id) : undefined;
  const link = selection?.kind === 'link' ? document.links.find((entry) => entry.id === selection.id) : undefined;
  const selectedDirection = arcs.get(direction);
  const sortedLoads = useMemo(() => [...(analysis?.links ?? [])].sort((a, b) => b.offered_load_ratio - a.offered_load_ratio), [analysis]);
  const proposedDocument = review && link
    ? { ...document, links: document.links.map((item) => {
      if (item.id !== link.id) return item;
      const field = item.source === review.proposed.source ? 'forward' : 'reverse';
      return { ...item, [field]: { ...item[field]!, bandwidth: review.proposed.capacity } };
    }) } : document;
  const loads = proposedView && review ? analysis?.links.map((item) =>
    edgeKey(item.source, item.destination) === direction ? review.proposed : item) : analysis?.links;
  const changeDirection = (key: string) => {
    setDirection(key); setCapacity(arcs.has(key) ? String(arcs.get(key)!.capacity) : ''); setReview(undefined);
    setProposedView(false); clearForecast();
  };
  const openSelection = (value: Selection) => {
    select(value);
    const selected = value?.kind === 'link' ? document.links.find((entry) => entry.id === value.id) : undefined;
    changeDirection(selected ? edgeKey(selected.source, selected.target) : '');
  };
  const compare = async () => {
    if (!selectedDirection) return;
    setWorking(true); setError(''); setReview(undefined); setProposedView(false); clearForecast();
    try {
      const result = await api<CapacityReview>(projectUrl(project) + '/gnnet-capacity-review', {
        method: 'POST', body: JSON.stringify({ revision, source: selectedDirection.source,
          target: selectedDirection.destination, bandwidth: Number(capacity) }),
      });
      setReview(result); setProposedView(true);
    } catch (err) { setError(err instanceof Error ? err.message : 'Review failed.'); }
    finally { setWorking(false); }
  };
  const estimate = async () => {
    if (!review || !current?.offered_rate) return;
    setEstimating(true); clearForecast();
    try {
      setForecast(await api<Forecast>(projectUrl(project) + '/gnnet-forecast', {
        method: 'POST', body: JSON.stringify({ revision, source: review.proposed.source,
          target: review.proposed.destination, bandwidth: review.proposed.capacity, flow_source: source, flow_target: target }),
      }));
    } catch (err) { setForecastError(err instanceof Error ? err.message : 'Provisional inference unavailable.'); }
    finally { setEstimating(false); }
  };
  const locked = working || estimating;
  return <div className="gnnet-workspace">
    {error && <div className="inline-error" role="alert">{error}</div>}
    <div className="gnnet-summary" role="region" aria-label="Configured network summary">
      <span><b>{document.nodes.length}</b> routers</span><span><b>{document.links.length}</b> connections</span>
      <span><b>{analysis?.active_flows.toLocaleString() ?? '…'}</b> active flows</span>
      <span><b>{sortedLoads.length ? pct(sortedLoads[0].offered_load_ratio) : '…'}</b> peak offered load</span>
    </div>
    <div className="gnnet-grid">
      <div>
        <StudioCanvas document={proposedView ? proposedDocument : document} selection={selection} readonly connect={stay}
          select={(value) => { if (!locked) openSelection(value); }} move={stay} route={route} loads={loads}/>
        <section className="workspace-card gnnet-card" aria-label="Archived flow route">
          <h3>Trace a flow</h3><p>Follow the exact router sequence supplied with this GNNet configuration.</p>
          <div className="studio-fields">
            <label>Flow source<select value={source} disabled={locked} onChange={(e) => chooseFlow(e.target.value, target)}>
              {document.nodes.map((n) => <option key={n.id} value={n.id}>Router {n.name}</option>)}</select></label>
            <label>Flow destination<select value={target} disabled={locked} onChange={(e) => chooseFlow(source, e.target.value)}>
              {document.nodes.map((n) => <option key={n.id} value={n.id}>Router {n.name}</option>)}</select></label>
          </div>
          {current ? <><p className="gnnet-route" aria-label="Ordered archived route">{current.route.join(' → ')}</p>
            <p>{routeEdges.length} hops · Offered rate {units(current.offered_rate)} GNNet units
              {bottleneck !== null && <> · Baseline bottleneck {units(bottleneck)} GNNet units</>}</p>
            <details><summary>Configured workload</summary><p>Mean packet size {units(current.packet_size)} in archived units.</p>
              <code>{current.workload}</code></details>
          </> : <p>No archived flow for this source and destination.</p>}
        </section>
      </div>
      <section className="workspace-card gnnet-card" aria-label="Component inspector">
        <h3>Inspect the network</h3>
        <label>Connection<select value={link?.id ?? ''} disabled={locked} onChange={(event) =>
          openSelection({ kind: 'link', id: event.target.value })}>
          <option value="" disabled>Select a connection</option>
          {document.links.map((entry) => <option value={entry.id} key={entry.id}>
            {entry.source} {entry.reverse ? '↔' : '→'} {entry.target}
          </option>)}</select></label>
        {sortedLoads[0] && <button className="control" disabled={locked} onClick={() => {
          const peak = sortedLoads[0];
          const entry = document.links.find((item) => [item.source, item.target].includes(peak.source)
            && [item.source, item.target].includes(peak.destination));
          if (entry) { select({ kind: 'link', id: entry.id }); changeDirection(edgeKey(peak.source, peak.destination)); }
        }}>Inspect peak load</button>}
        {device && <div><h4>Router {device.name}</h4><p>Archived topology device</p>
          {Object.entries(device.attributes).map(([key, value]) => <p key={key}>{key} · {String(value)}</p>)}</div>}
        {link && <form onSubmit={(event) => { event.preventDefault(); void compare(); }}>
          <label>Link direction<select value={direction} disabled={locked} onChange={(e) => changeDirection(e.target.value)}>
            <option value={edgeKey(link.source, link.target)}>{link.source} → {link.target}</option>
            {link.reverse && <option value={edgeKey(link.target, link.source)}>{link.target} → {link.source}</option>}
          </select></label>
          {selectedDirection && <>
            <p>Capacity {units(selectedDirection.capacity)} GNNet units</p>
            <p>{pct(selectedDirection.offered_load_ratio)} offered load · {selectedDirection.flow_traversals} route traversals</p>
            <p>Archived outgoing port {String((link.source === selectedDirection.source ? link.forward : link.reverse)?.port ?? 'unknown')}</p>
          </>}
          <label>Proposed capacity (GNNet units)<input required type="number" min="0.000001" max="100000000" step="any"
            value={capacity} disabled={locked} onChange={(e) => { setCapacity(e.target.value); setReview(undefined); setProposedView(false); clearForecast(); }}/></label>
          <button className="action" type="submit" disabled={locked || !selectedDirection || !capacity}>
            {working ? 'Calculating…' : 'Compare capacity'}
          </button>
        </form>}
        <details className="disclosure"><summary>Structure and provenance</summary>
          <p>{analysis?.strong_components.length ?? '…'} strongly connected components · {analysis?.physical_bridges.length ?? '…'} undirected bridges</p>
          <p>{document.provenance.dataset} · Training-domain example · Scenario {document.provenance.scenario}</p>
          <p>{document.provenance.archive}</p><p>Routing file {document.provenance.routing}</p>
          <p>Explicit routes stored. FRR translation requires a separate routing check.</p>
        </details>
      </section>
    </div>
    {review && <section className="workspace-card gnnet-card" aria-label="Capacity comparison">
      <div className="library-section"><div><h3>Capacity comparison</h3>
        <p>{review.baseline.source} → {review.baseline.destination} · Calculated from the same workload and archived routes</p></div>
        <div className="option-group">
          <button className="control" aria-pressed={!proposedView} onClick={() => setProposedView(false)}>Saved overlay</button>
          <button className="control" aria-pressed={proposedView} onClick={() => setProposedView(true)}>Proposed overlay</button>
          {save && <button className="control" disabled={locked} onClick={() => save(proposedDocument)}>Save proposed capacity</button>}
          <button className="control" disabled={locked} onClick={() => exportReview({
            format: 'impacttwin.gnnet-review.v1', project, revision, baseline: document, comparison: review,
            selected_flow: current ?? null, provisional_estimates: forecast ?? null,
          })}>Export comparison</button>
        </div>
      </div>
      <div className="gnnet-summary"><span><b>{pct(review.baseline.offered_load_ratio)}</b> saved offered load</span>
        <span><b>{pct(review.proposed.offered_load_ratio)}</b> proposed offered load</span>
        <span><b>{review.affected_flows.length}</b> flows using this direction</span></div>
      <p>Offered load is configured demand divided by capacity. Above 100% means the proposed link cannot carry the full offer at that rate.</p>
      <details><summary>Inspect affected flows</summary><ul className="gnnet-affected">
        {review.affected_flows.map((flow) => <li key={edgeKey(flow.source, flow.target)}>
          <button className="control" disabled={locked} onClick={() => chooseFlow(flow.source, flow.target)}>
            {flow.source} → {flow.target}</button> Bottleneck {units(flow.before_bottleneck)} → {units(flow.proposed_bottleneck)}
        </li>)}</ul></details>
      <h4>Provisional research estimates</h4>
      <p>Compare four local checkpoints for the selected flow {source} → {target}. These estimates are for simulator research.</p>
      <button className="control" disabled={locked || !current?.offered_rate} onClick={() => void estimate()}>
        {estimating ? 'Running local inference…' : 'Estimate selected flow'}
      </button>
      {forecastError && <p role="alert">{forecastError}</p>}
      {forecast && <div className="table-scroll"><table>
        <thead><tr><th>Architecture</th><th>Metric</th><th>Saved</th><th>Proposed</th><th>Difference</th></tr></thead>
        <tbody>{forecast.outputs.flatMap((model) => Object.entries(targets).map(([key, label]) => {
          const row = model.targets[key];
          return <tr key={model.architecture + key}><th title={model.checkpoint_sha256}>{model.architecture}</th>
            <td>{label}</td><td>{row.baseline.toPrecision(4)}</td><td>{row.proposed.toPrecision(4)}</td>
            <td>{row.delta.toPrecision(4)}</td></tr>;
        }))}</tbody>
      </table></div>}
    </section>}
  </div>;
}
