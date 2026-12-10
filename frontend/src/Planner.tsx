import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowRight, CircleAlert, FlaskConical, Info, ShieldCheck } from 'lucide-react';
import { api } from './api';
import { trialKey, type Evidence, type Trial } from './ChangeWorkspace';

type Kind = 'cost' | 'failure' | 'bandwidth';
type Link = { source: string; destination: string; cost: number; capacity: number | null; port: string; link_id: string };
type NetworkState = { baseline_id: string; source: string; nodes: string[]; links: Link[] };
type Flow = { source: string; destination: string; reachable: boolean; cost: number | null; next_hops: string[]; edges: [string, string][] };
type ComparedLink = Pick<Link, 'source' | 'destination' | 'cost' | 'capacity'> & { offered_load_ratio: number | null };
type Side = { flows: Flow[]; links: ComparedLink[] };
type Comparison = { baseline: Side; proposed: Side };
type Review = {
  comparison: Comparison; alternatives: { label: string; comparison: Comparison }[];
  route_pairs_changed: [string, string][]; unreachable_pairs: [string, string][]; fewer_next_hops: [string, string][];
  selected_link_load_ratio: number | null; prediction: { reasons: string[] };
};
const positions: Record<string, [number, number]> = { r1: [55, 92], r2: [151, 39], r3: [151, 144], r4: [263, 92], r5: [354, 92] };
const edgeKey = (a: string, b: string) => [a, b].sort().join('/');
const route = (phase: Side, key: string) => phase.flows.find((r) => r.source + ':' + r.destination === key);
const router = (name: string) => name.toUpperCase();
const routeName = (key: string) => router(key).replace(':', ' → ');
const next = (flow?: Flow) => flow?.reachable ? flow.next_hops.map(router).join(', ') : 'Unreachable';
const sortedEdges = (edges: [string, string][]) => edges.map((edge) => edge.join(':')).sort().join(',');

function matchingTrial(evidence: Evidence | null, result: Review, kind: Kind, link: Link, cost: number, cap: number, demand: number): Trial | undefined {
  if (link.link_id !== 'r1-r2' || (kind !== 'failure' && link.source !== 'r1')) return;
  return evidence?.trials.filter((trial) => {
    if (!trial.restoration_verified) return false;
    const before = trial.phases.find((row) => row.phase === 'baseline');
    const after = trial.phases.find((row) => row.phase === 'changed');
    if (!before || !after) return false;
    if (kind === 'cost' && (trial.action !== 'ospf_cost_change' || after.cost !== cost)) return false;
    if (kind === 'failure' && trial.action !== 'link_failure') return false;
    if (kind === 'bandwidth' && (!['bandwidth_change', 'bandwidth_and_traffic'].includes(trial.action)
        || after.traffic?.configured_cap_bps !== cap * 1e6 || after.traffic?.offered_bps !== demand * 1e6
        || before.traffic?.offered_bps !== demand * 1e6)) return false;
    return ([['baseline', before], ['proposed', after]] as const).every(([key, phase]) =>
      result.comparison[key].flows.every((flow) => {
        const observed = phase.calculated[flow.source + ':' + flow.destination];
        return observed?.metric === flow.cost && !!observed.edges && sortedEdges(observed.edges) === sortedEdges(flow.edges);
      }));
  }).at(-1);
}

function NetworkMap({ network, links, flow, selected, label }: { network: NetworkState; links?: ComparedLink[]; flow?: Flow; selected: string; label: string }) {
  const visible = new Set((links ?? network.links).map((l) => edgeKey(l.source, l.destination)));
  const path = new Set(flow?.edges.map(([a, b]) => edgeKey(a, b)) ?? []);
  return <svg className="network-map" viewBox="0 0 410 181" role="img" aria-label={label}>
    {network.links.filter((l) => l.source < l.destination).map((link) => {
      const p = positions[link.source], q = positions[link.destination], key = edgeKey(link.source, link.destination);
      return <g key={key}>
        {link.link_id === selected && <line className="selected-wire" x1={p[0]} y1={p[1]} x2={q[0]} y2={q[1]}/>}
        <line className={path.has(key) ? 'with-route' : visible.has(key) ? 'wire' : 'off-wire'}
          x1={p[0]} y1={p[1]} x2={q[0]} y2={q[1]}/>
      </g>;
    })}
    {network.nodes.map((node) => {
      const [x, y] = positions[node];
      return <g key={node} className={node === flow?.source || node === flow?.destination ? 'flow-node' : ''}>
        <rect x={x - 20} y={y - 15} width="40" height="30" rx="7"/><text x={x} y={y + 4} textAnchor="middle">{router(node)}</text>
      </g>;
    })}
  </svg>;
}

export default function Planner({ evidence, evidenceError, showTrial }: {
  evidence: Evidence | null; evidenceError: boolean; showTrial: (key?: string) => void;
}) {
  const [network, setNetwork] = useState<NetworkState | null>(null);
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState('');
  const [requestError, setRequestError] = useState('');
  const [kind, setKind] = useState<Kind>('cost');
  const [linkId, setLinkId] = useState('r1-r2');
  const [source, setSource] = useState('r1');
  const [cost, setCost] = useState('50');
  const [cap, setCap] = useState('2');
  const [demand, setDemand] = useState('8');
  const [flow, setFlow] = useState('r1:r5');
  const [result, setResult] = useState<Review | null>(null);
  const [pending, setPending] = useState(false);
  const [option, setOption] = useState(-1);
  const [validationCommand, setValidationCommand] = useState('');
  const brief = useRef<HTMLElement>(null);
  useEffect(() => {
    const control = new AbortController();
    setLoading(true);
    setError('');
    api<NetworkState>('/api/planner/network', { signal: control.signal })
      .then(setNetwork)
      .catch((err: Error) => { if (!control.signal.aborted) setError(err.message); })
      .finally(() => { if (!control.signal.aborted) setLoading(false); });
    return () => control.abort();
  }, [refresh]);
  useEffect(() => { if (result) brief.current?.focus(); }, [result]);

  const directions = network?.links.filter((link) => link.link_id === linkId) ?? [];
  const selected = directions.find((link) => link.source === source) ?? directions[0];
  const reset = () => { setResult(null); setOption(-1); setRequestError(''); setValidationCommand(''); };
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!network || !selected || pending) return;
    reset();
    setPending(true);
    try {
      setResult(await api<Review>('/api/planner/review', { method: 'POST', body: JSON.stringify({
        baseline_id: network.baseline_id, kind, link_id: selected.link_id, source: selected.source,
        ...(kind === 'cost' ? { cost: Number(cost) } : kind === 'bandwidth' ?
          { cap_mbps: Number(cap), offered_mbps: Number(demand) } : {}),
      }) }));
    } catch (err) {
      setRequestError(err instanceof Error ? err.message : 'Could not calculate the change.');
    } finally {
      setPending(false);
    }
  };
  if (loading || error || !network) return <section className="workspace-card">
    <h1>Plan a network change</h1>
    {loading ? <p role="status">Loading the saved network configuration…</p>
      : <><p role="alert">{error || 'The network configuration is unavailable.'}</p><button className="control" onClick={() => setRefresh(refresh + 1)}>Retry network load</button></>}
  </section>;
  const displayed = result && (result.alternatives[option]?.comparison ?? result.comparison);
  const after = displayed ? route(displayed.proposed, flow) : undefined;
  const proposedRoute = displayed?.proposed.flows;
  const losses = option < 0 ? result?.unreachable_pairs.length ?? 0 : proposedRoute?.filter((item) => !item.reachable).length ?? 0;
  const reduced = option < 0 ? result?.fewer_next_hops.length ?? 0 : proposedRoute?.filter((item, i) =>
    item.reachable && item.next_hops.length < (displayed?.baseline.flows[i].next_hops.length ?? 0)).length ?? 0;
  const changed = option < 0 ? result?.route_pairs_changed.length ?? 0 : proposedRoute?.filter((item, i) =>
    displayed && (item.cost !== displayed.baseline.flows[i].cost || sortedEdges(item.edges) !== sortedEdges(displayed.baseline.flows[i].edges))).length ?? 0;
  const ratio = option < 0 ? result?.selected_link_load_ratio : displayed?.proposed.links.find((l) =>
    l.source === selected?.source && l.destination === selected.destination)?.offered_load_ratio;
  const match = result && selected ? matchingTrial(evidence, result, kind, selected, Number(cost), Number(cap), Number(demand)) : undefined;
  const matchingProbe = match && evidence && (evidence.source + ':' + evidence.destination) === flow;
  const recent = evidence?.trials.filter((trial) => trial.restoration_verified).at(-1);
  const restoredPairs = Object.values(recent?.restored_reachability ?? {});
  const validationMode = selected?.link_id !== 'r1-r2' ? null : kind === 'failure' ? 'link_failure' :
    selected.source !== 'r1' ? null : kind === 'cost' && Number(cost) === 50 ? 'ospf_cost_change' :
      kind === 'bandwidth' && Number(cap) === 2 && Number(demand) === 8 ? 'bandwidth_change' : null;
  const prepareValidation = () => {
    const timestamp = new Date().toISOString().replace(/[^0-9]/g, '');
    setValidationCommand('.\\.venv\\Scripts\\python.exe scripts/run_lab_cost_trials.py --distro Debian --mode ' +
      validationMode + ' --repetitions 1 --packets 20 --out data/processed/lab/validation-' + timestamp + '.json');
  };
  return <>
    <div className="planner-title">
      <div><h1>Plan a network change</h1><p>See who loses connectivity or a backup path before changing a router.</p></div>
      <span className="scope-mark"><ShieldCheck size={16}/> Read-only planning</span>
    </div>
    <nav aria-label="Planning workflow" className="workflow-nav">
      <a href="#network">Understand network</a><a href="#proposal">Propose change</a>
      {result ? <><a href="#impact">Review impact and risks</a><a href="#alternatives">Explore alternatives</a><a href="#validation">Validate and compare</a></>
        : <><span>Review impact and risks</span><span>Explore alternatives</span><span>Validate and compare</span></>}
    </nav>
    <div className="planning-grid">
      <section className="workspace-card network-card" id="network">
        <div className="card-header"><div><h2>Current network</h2><p>{network.source}</p></div><span className="state-tag">Configured</span></div>
        <NetworkMap network={network} selected={linkId} label="Current network, with the selected link highlighted"/>
        <div className="network-facts">
          <div><strong>{network.nodes.length}</strong><span>routers</span></div>
          <div><strong>{new Set(network.links.map((l) => l.link_id)).size}</strong><span>physical links</span></div>
          <div><strong>Single area</strong><span>OSPF routing</span></div>
        </div>
        <div className="baseline-note"><Info size={17}/><p>This is the saved baseline. Live routes can drift from this configuration.</p></div>
      </section>
      <form className="workspace-card proposal-card" id="proposal" onSubmit={(event) => void submit(event)}>
        <div className="card-header"><div><h2>Propose a change</h2><p>Review the prefilled example or enter your own change.</p></div></div>
        <fieldset disabled={pending}>
          <label htmlFor="change-kind">Change type</label>
          <select id="change-kind" value={kind} onChange={(event) => { setKind(event.target.value as Kind); reset(); }}>
            <option value="cost">Change OSPF cost</option><option value="failure">Simulate link failure</option><option value="bandwidth">Set a bandwidth cap and traffic offer</option>
          </select>
          <label htmlFor="change-link">Physical link</label>
          <select id="change-link" value={linkId} onChange={(event) => {
            setLinkId(event.target.value);
            setSource(network.links.find((link) => link.link_id === event.target.value)?.source ?? '');
            reset();
          }}>
            {network.links.filter((link) => link.source < link.destination).map((link) =>
              <option value={link.link_id} key={link.link_id}>{router(link.source)} ↔ {router(link.destination)}</option>)}
          </select>
          {kind !== 'failure' && <><label htmlFor="direction">Outgoing interface</label>
            <select id="direction" value={selected?.source} onChange={(event) => { setSource(event.target.value); reset(); }}>
              {directions.map((link) => <option key={link.source} value={link.source}>{router(link.source)} {link.port} → {router(link.destination)}</option>)}
            </select>
          </>}
          {kind === 'cost' && <><label htmlFor="new-cost">Proposed OSPF cost</label>
            <input id="new-cost" type="number" min={1} max={65535} step={1} required value={cost}
              aria-describedby="change-help" onChange={(event) => { setCost(event.target.value); reset(); }}/>
            <p id="change-help">Current cost {selected?.cost}. OSPF prefers a lower total path cost. Cost has no time unit.</p></>}
          {kind === 'failure' && <p id="change-help">Remove the selected link in both directions and recalculate reachable pairs.</p>}
          {kind === 'bandwidth' && <><div className="offer-inputs"><div><label htmlFor="cap">Cap (Mb/s)</label>
            <input id="cap" type="number" min=".01" max="100000" step=".01" required value={cap} onChange={(event) => { setCap(event.target.value); reset(); }}/></div>
            <div><label htmlFor="demand">Offered traffic (Mb/s)</label><input id="demand" type="number" min=".01" max="100000" step=".01" required value={demand}
              onChange={(event) => { setDemand(event.target.value); reset(); }}/></div></div>
            <p id="change-help">Use a planned source-to-neighbor rate. Traffic from other flows is unspecified.</p></>}
          <button className="action" type="submit">{pending ? 'Calculating…' : 'Review impact'}<ArrowRight size={17}/></button>
        </fieldset>
        {requestError && <div className="inline-error" role="alert"><p>{requestError}</p>
          <button type="button" className="control" onClick={() => { reset(); setRefresh(refresh + 1); }}>Refresh network</button></div>}
      </form>
    </div>
    {!result && <section className="workspace-card latest-evidence">
      <FlaskConical size={20}/><div><h2>Lab evidence</h2>
        <p>{restoredPairs.length ? 'Last recorded restoration: ' + restoredPairs.filter(Boolean).length + '/' + restoredPairs.length +
          ' directed router pairs passed their reachability checks. The result is from the isolated lab.' :
          recent ? 'Previous lab trials include measured RTT, receiver goodput and restoration checks.' :
          evidenceError ? 'The lab evidence could not be loaded.' : 'Recorded lab measurements will appear here when available.'}</p></div>
      <button className="control" onClick={() => showTrial(recent && trialKey(recent))}>View lab evidence</button>
    </section>}
    {result && displayed && <>
      <section className="workspace-card impact-card" id="impact" ref={brief} tabIndex={-1} aria-label="Impact and risks">
        <div className="card-header"><div><h2>Impact and risks</h2><p>Calculated from the saved OSPF configuration and your proposal.</p></div><span className="state-tag">Calculated</span></div>
        <div className="decision-summary">
          <CircleAlert size={22}/><div><strong>{losses ? losses + ' directed paths lose reachability' :
            reduced ? reduced + ' directed paths lose next-hop choices' :
              changed ? 'Routing changes with reachability retained' : 'Calculated routes stay the same'}</strong>
            <p>{losses ? 'Keep the link available or compare a cost change before considering this proposal.' :
              reduced ? 'Fewer equal-cost choices can concentrate traffic. Compare an alternative or validate under representative load.' :
              'Check the performance evidence before using this change to meet a service target.'}</p>
            {kind === 'bandwidth' && <p>{ratio == null ? 'The selected link’s share of traffic is unknown.' :
              'Declared demand is ' + (ratio * 100).toFixed(0) + '% of the cap on this link. ' +
              (ratio > 1 ? 'Offer exceeds capacity for this flow alone.' : 'Other flows can still use the same link.')}</p>}</div>
        </div>
        <div className="route-toolbar"><label htmlFor="review-route">Inspect a directed route</label><select id="review-route" value={flow} onChange={(event) => setFlow(event.target.value)}>
          {result.comparison.baseline.flows.map((r) => <option key={r.source + ':' + r.destination} value={r.source + ':' + r.destination}>{router(r.source)} → {router(r.destination)}</option>)}
        </select></div>
        <div className="side-by-side">
          {([{ title: 'Current', phase: displayed.baseline }, { title: result.alternatives[option]?.label ?? 'Proposed', phase: displayed.proposed }]).map((side) => {
            const selectedRoute = route(side.phase, flow);
            return <div className="route-panel" key={side.title}><h3>{side.title}</h3>
              <NetworkMap network={network} links={side.phase.links} flow={selectedRoute} selected={linkId} label={side.title + ' topology for ' + routeName(flow)}/>
              <p><b>Next routers</b> {next(selectedRoute)} <span>·</span> <b>OSPF cost</b> {selectedRoute?.cost ?? 'Unavailable'}</p>
            </div>;
          })}
        </div>
        <p className="mini-legend">Teal highlights the chosen route. Dashed rust marks a removed link. Amber marks the link under review.</p>
        <p className="mini-legend">A next router is where the source forwards traffic first. Multiple equal-cost choices can carry traffic, but the split is unspecified.</p>
        <details className="disclosure"><summary>Routing table and affected paths</summary><div className="table-scroll">
          <table><thead><tr><th>Directed route</th><th>Current next routers</th><th>Compared next routers</th><th>Cost change</th></tr></thead>
            <tbody>{displayed.baseline.flows.map((a) => {
              const key = a.source + ':' + a.destination;
              const b = route(displayed.proposed, key);
              return <tr key={key}><th>{routeName(key)}</th><td>{next(a)}</td><td>{next(b)}</td><td>{a.cost ?? '—'} → {b?.cost ?? '—'}</td></tr>;
            })}</tbody></table></div></details>
        <div className="forecast-note"><span className="state-tag">Predicted performance</span><strong>Unavailable for this network</strong>
          <p>{result.prediction.reasons.join(' ')}</p></div>
      </section>
      <section className="workspace-card" id="alternatives">
        <div className="card-header"><div><h2>Explore alternatives</h2><p>Switch the topology comparison without editing your proposal.</p></div></div>
        <div className="option-group" aria-label="Comparison option">
          <button type="button" className="control" aria-pressed={option === -1} onClick={() => setOption(-1)}>Proposed change</button>
          {result.alternatives.map((item, index) => <button type="button" className="control" key={item.label} aria-pressed={option === index}
            onClick={() => setOption(index)}>{item.label}</button>)}
        </div>
        {option >= 0 && <p role="status">Alternative selected. {displayed.proposed.flows.filter((item) => !item.reachable).length} unreachable directed routes.
          {after && <> {routeName(flow)} via {next(after)}.</>} <a href="#impact">See comparison</a></p>}
      </section>
      <section className="workspace-card" id="validation">
        <div className="card-header"><div><h2>Validate and compare results</h2><p>Lab recordings for the original proposal.</p></div><span className="state-tag">Measured evidence</span></div>
        {evidence?.restoration_pending && <p role="alert">A local trial is waiting for restoration verification.</p>}
        {match ? <>
          <p><b>{match.origin === 'archive' ? 'Archived' : 'Recorded'} isolated lab trial matched.</b> Calculated and installed routes agreed in the latest matching recording.</p>
          {matchingProbe && kind !== 'bandwidth' && <div className="measured-strip">{match.phases.map((phase) =>
            <div key={phase.phase}><span>{phase.phase === 'changed' ? 'Intervention' : phase.phase}</span>
              <strong>{phase.measured.rtt_ms == null ? 'Unavailable' : phase.measured.rtt_ms.toFixed(3) + ' ms'}</strong>
              <small>{phase.measured.received}/{phase.measured.transmitted} ICMP replies</small></div>)}</div>}
          {matchingProbe && kind !== 'bandwidth' && <p>RTT is round-trip time in this recorded lab trial. It does not establish a latency improvement.</p>}
          {kind === 'bandwidth' && <p>The matched trial measures receiver goodput on the direct link. Open the recording for the before-and-after figures.</p>}
          {!matchingProbe && evidence && kind !== 'bandwidth' && <p>This route was checked for routing agreement. The RTT probe used {router(evidence.source)} → {router(evidence.destination)}.</p>}
          <button className="control" onClick={() => showTrial(trialKey(match))}>Open matching lab trial <ArrowRight size={15}/></button>
        </> : <><p><b>{evidenceError ? 'Recorded lab evidence is unavailable.' : 'No verified lab recording matches this proposal.'}</b>
          {' '}Validate under representative traffic before making a performance claim.</p>
          <button className="control" onClick={() => showTrial()}>Browse recorded lab trials</button></>}
        <details className="disclosure"><summary>How to validate a new proposal</summary>
          <p>The bounded lab runner checks the starting configuration, applies the intervention and verifies restoration. Run it on the isolated lab host only.</p>
          {validationMode ? <><button type="button" className="control" disabled={evidence?.restoration_pending}
            onClick={prepareValidation}>Prepare lab validation command</button>
            {validationCommand && <pre className="validation-command">{validationCommand}</pre>}
          </> : <p>This specific proposal is outside the runner’s verified change set. It can still be reviewed as a calculation.</p>}
        </details>
      </section>
    </>}
  </>;
}
