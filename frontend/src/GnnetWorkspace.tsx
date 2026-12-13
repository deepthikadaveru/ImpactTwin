import { useEffect, useMemo, useRef, useState } from 'react';
import { api } from './api';
import GnnetAnalysis, { NetworkTerm } from './GnnetAnalysis';
import GnnetForecastSummary, { targets, type Estimate, type NetworkForecast } from './GnnetForecastSummary';
import StudioCanvas from './StudioCanvas';
import { projectUrl, type GnnetDocument, type Route, type Selection } from './studioTypes';

type Load = { source: string; destination: string; capacity: number; offered_rate: number;
  offered_load_ratio: number; flow_traversals: number };
type Analysis = { active_flows: number; links: Load[]; strong_components: string[][];
  physical_bridges: string[][]; physical_articulations: string[] };
type CapacityReview = { baseline: Load; proposed: Load; affected_flows: { source: string; target: string;
  before_bottleneck: number; proposed_bottleneck: number }[] };
type Forecast = { outputs: { architecture: string; checkpoint_sha256: string; targets: Record<string, Estimate> }[] };
type Mode = 'Guided' | 'Advanced' | 'Research';
type Alternative = { name: string; baseline_sha256: string; review: CapacityReview };
const modes: Mode[] = ['Guided', 'Advanced', 'Research'];
const units = (value: number) => Number(value.toPrecision(6)).toLocaleString();
const pct = (value: number) => (value * 100).toFixed(1) + '%';
const edgeKey = (source: string, target: string) => source + ':' + target;
const stay = () => {};

export default function GnnetWorkspace({ document, project, revision, planRequest, save, exportReview }: {
  document: GnnetDocument; project: string; revision: number;
  planRequest: number;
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
  const [networkForecast, setNetworkForecast] = useState<NetworkForecast>();
  const [forecastError, setForecastError] = useState('');
  const [estimating, setEstimating] = useState<'flow' | 'network'>();
  const [mode, setMode] = useState<Mode>('Guided');
  const [picking, setPicking] = useState<'source' | 'target'>();
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(950);
  const [alternativeName, setAlternativeName] = useState('');
  const [alternatives, setAlternatives] = useState<Alternative[]>([]);
  const [alternativesLoading, setAlternativesLoading] = useState(true);
  const [alternativeError, setAlternativeError] = useState('');
  const [savingAlternative, setSavingAlternative] = useState(false);
  const inspector = useRef<HTMLElement>(null);
  const lastPlanRequest = useRef(planRequest);
  const clearForecast = () => { setForecast(undefined); setForecastError(''); };
  const resetComparison = () => {
    setReview(undefined); setProposedView(false); setNetworkForecast(undefined); clearForecast();
  };
  const chooseFlow = (a: string, b: string) => {
    setSource(a); setTarget(b); setStep(0); setPlaying(false); setPicking(undefined); clearForecast();
  };
  useEffect(() => {
    if (lastPlanRequest.current === planRequest) return;
    lastPlanRequest.current = planRequest;
    inspector.current?.focus();
  }, [planRequest]);
  useEffect(() => {
    const request = new AbortController();
    api<Analysis>(projectUrl(project) + '/gnnet-analysis?revision=' + revision, { signal: request.signal })
      .then(setAnalysis).catch((err) => { if (!request.signal.aborted) setError(err.message); });
    return () => request.abort();
  }, [project, revision]);
  useEffect(() => {
    const request = new AbortController();
    api<Alternative[]>(projectUrl(project) + '/gnnet-alternatives?revision=' + revision, { signal: request.signal })
      .then(setAlternatives)
      .catch((err) => { if (!request.signal.aborted) setAlternativeError(err.message); })
      .finally(() => { if (!request.signal.aborted) setAlternativesLoading(false); });
    return () => request.abort();
  }, [project, revision]);
  const current = document.flows.find((flow) => flow.route[0] === source && flow.route.at(-1) === target);
  const lastStep = (current?.route.length ?? 1) - 1;
  useEffect(() => {
    if (!playing) return;
    if (step >= lastStep) { setPlaying(false); return; }
    const timer = window.setTimeout(() => setStep(step + 1), speed);
    return () => window.clearTimeout(timer);
  }, [lastStep, playing, speed, step]);
  const arcs = useMemo(() => new Map(analysis?.links.map((link) => [edgeKey(link.source, link.destination), link])), [analysis]);
  const routeEdges = current?.route.slice(1).map((to, i): [string, string] => [current.route[i], to]) ?? [];
  const routeLoads = routeEdges.flatMap(([a, b]) => {
    const key = edgeKey(a, b);
    const load = proposedView && review && key === direction ? review.proposed : arcs.get(key);
    return load ? [load] : [];
  });
  const bottleneck = routeLoads.length && routeLoads.length === routeEdges.length
    ? routeLoads.reduce((weakest, item) => item.capacity < weakest.capacity ? item : weakest) : undefined;
  const route: Route | undefined = current ? { source, destination: target, reachable: true, cost: null, ecmp: false,
    edges: routeEdges, configured_demand: current.offered_rate, bottleneck_capacity: bottleneck?.capacity ?? null } : undefined;
  const device = selection?.kind === 'device' ? document.nodes.find((node) => node.id === selection.id) : undefined;
  const link = selection?.kind === 'link' ? document.links.find((entry) => entry.id === selection.id) : undefined;
  const proposalLink = document.links.find((item) => direction === edgeKey(item.source, item.target)
    || (item.reverse && direction === edgeKey(item.target, item.source)));
  const selectedDirection = arcs.get(direction);
  const sortedLoads = useMemo(() => [...(analysis?.links ?? [])].sort((a, b) => b.offered_load_ratio - a.offered_load_ratio), [analysis]);
  const proposedDocument = review && proposalLink
    ? { ...document, links: document.links.map((item) => {
      if (item.id !== proposalLink.id) return item;
      const field = item.source === review.proposed.source ? 'forward' : 'reverse';
      return { ...item, [field]: { ...item[field]!, bandwidth: review.proposed.capacity } };
    }) } : document;
  const loads = proposedView && review ? analysis?.links.map((item) =>
    edgeKey(item.source, item.destination) === direction ? review.proposed : item) : analysis?.links;
  const changeDirection = (key: string) => {
    setDirection(key); setCapacity(arcs.has(key) ? String(arcs.get(key)!.capacity) : '');
    resetComparison();
  };
  const openSelection = (value: Selection) => {
    if (value?.kind === 'device' && picking) {
      chooseFlow(picking === 'source' ? value.id : source, picking === 'target' ? value.id : target);
      select(value);
      return;
    }
    if (value?.kind !== 'link') { select(value); return; }
    select(value);
    const selected = document.links.find((entry) => entry.id === value.id);
    if (selected && ![edgeKey(selected.source, selected.target), edgeKey(selected.target, selected.source)].includes(direction)) {
      changeDirection(edgeKey(selected.source, selected.target));
    }
  };
  const compare = async () => {
    if (!selectedDirection) return;
    setWorking(true); setError(''); resetComparison();
    try {
      const result = await api<CapacityReview>(projectUrl(project) + '/gnnet-capacity-review', {
        method: 'POST', body: JSON.stringify({ revision, source: selectedDirection.source,
          target: selectedDirection.destination, bandwidth: Number(capacity) }),
      });
      setReview(result); setProposedView(true);
    } catch (err) { setError(err instanceof Error ? err.message : 'Review failed.'); }
    finally { setWorking(false); }
  };
  const estimate = async (scope: 'flow' | 'network') => {
    if (!review || (scope === 'flow' && !current?.offered_rate)) return;
    setEstimating(scope); setForecastError('');
    const proposal = { revision, source: review.proposed.source,
      target: review.proposed.destination, bandwidth: review.proposed.capacity };
    try {
      if (scope === 'network') {
        setNetworkForecast(await api<NetworkForecast>(projectUrl(project) + '/gnnet-network-forecast', {
          method: 'POST', body: JSON.stringify(proposal),
        }));
      } else {
        setForecast(await api<Forecast>(projectUrl(project) + '/gnnet-forecast', {
          method: 'POST', body: JSON.stringify({ ...proposal, flow_source: source, flow_target: target }),
        }));
      }
    } catch (err) { setForecastError(err instanceof Error ? err.message : 'Provisional inference unavailable.'); }
    finally { setEstimating(undefined); }
  };
  const saveAlternative = async () => {
    const name = alternativeName.trim();
    if (!review || !name || alternatives.some((item) => item.name === name)) return;
    setSavingAlternative(true); setAlternativeError('');
    const { source, destination, capacity } = review.proposed;
    try {
      const item = await api<Alternative>(projectUrl(project) + '/gnnet-alternatives', {
        method: 'POST', body: JSON.stringify({ name, revision, source, target: destination, bandwidth: capacity }),
      });
      setAlternatives((saved) => [...saved, item]);
      setAlternativeName('');
    } catch (err) {
      setAlternativeError(err instanceof Error ? err.message : 'Could not save the alternative.');
    } finally { setSavingAlternative(false); }
  };
  const openAlternative = (item: Alternative) => {
    const { source, destination, capacity } = item.review.proposed;
    const connection = document.links.find((link) =>
      (link.source === source && link.target === destination) ||
      (link.reverse && link.source === destination && link.target === source));
    if (!connection) return;
    resetComparison();
    select({ kind: 'link', id: connection.id });
    setDirection(edgeKey(source, destination));
    setCapacity(String(capacity));
    setReview(item.review);
    setProposedView(true);
  };
  const locked = working || estimating !== undefined || savingAlternative;
  const nextLink = routeLoads[step];
  const currentRouter = current?.route[step];
  const nextRouter = current?.route[step + 1];
  const loadScale = review ? Math.max(1, review.baseline.offered_load_ratio, review.proposed.offered_load_ratio) : 1;
  return <div className="gnnet-workspace">
    {error && <div className="inline-error" role="alert">{error}</div>}
    <div className="gnnet-mode-bar">
      <div role="group" aria-label="Workspace mode" className="option-group">
        {modes.map((item) => <button className="control" key={item} aria-pressed={mode === item}
          onClick={() => setMode(item)}>{item}</button>)}
      </div>
      <p>{mode === 'Guided' ? 'Follow a route, then try changing the capacity of a connection.'
        : mode === 'Advanced' ? 'Inspect directed links, demand between routers and structural resilience.'
          : 'Check the archive, evidence types and local model results for this network.'}</p>
    </div>
    <div className="gnnet-summary" role="region" aria-label="Configured network summary">
      <span><b>{document.nodes.length}</b> routers</span><span><b>{document.links.length}</b> connections</span>
      <span><b>{analysis?.active_flows.toLocaleString() ?? '…'}</b> active flows</span>
      <span><b>{sortedLoads.length ? pct(sortedLoads[0].offered_load_ratio) : '…'}</b> peak offered load</span>
    </div>
    <div className="gnnet-grid">
      <div>
        {picking && <p className="gnnet-pick" role="status">Select the {picking === 'source' ? 'source' : 'destination'} router on the graph, or use the list below.
          <button className="control" onClick={() => setPicking(undefined)}>Cancel selection</button></p>}
        <StudioCanvas document={proposedView ? proposedDocument : document} selection={selection} readonly connect={stay}
          select={(value) => { if (!locked) openSelection(value); }} move={stay} route={route} loads={loads}
          journey={currentRouter === undefined ? undefined : { current: currentRouter, next: nextRouter }}/>
        <section className="workspace-card gnnet-card" aria-label="Archived flow route">
          <h3>Trace a flow</h3><p>Follow the exact router sequence supplied with this GNNet configuration.</p>
          <div className="studio-fields">
            <label>Flow source<select value={source} disabled={locked} onChange={(e) => chooseFlow(e.target.value, target)}>
              {document.nodes.map((n) => <option key={n.id} value={n.id}>Router {n.name}</option>)}</select></label>
            <label>Flow destination<select value={target} disabled={locked} onChange={(e) => chooseFlow(source, e.target.value)}>
              {document.nodes.map((n) => <option key={n.id} value={n.id}>Router {n.name}</option>)}</select></label>
          </div>
          <div className="option-group">
            <button className="control" disabled={locked} aria-pressed={picking === 'source'} onClick={() => setPicking('source')}>Pick source on graph</button>
            <button className="control" disabled={locked} aria-pressed={picking === 'target'} onClick={() => setPicking('target')}>Pick destination on graph</button>
          </div>
          {current ? <><p className="gnnet-route" aria-label="Ordered archived route">{current.route.join(' → ')}</p>
            <div className="gnnet-journey" aria-label="Packet journey">
              <p className="gnnet-journey-cue" aria-live={playing ? 'off' : 'polite'}>
                <strong>Router {currentRouter}</strong> · Step {step + 1} of {current.route.length}
                {nextRouter === undefined ? ' · Destination reached' : ' · Next hop to router ' + nextRouter}
              </p>
              {nextLink && <p>Next connection · Capacity {units(nextLink.capacity)} GNNet units · {pct(nextLink.offered_load_ratio)} offered load across {nextLink.flow_traversals} flows</p>}
              <div className="option-group">
                <button className="control" disabled={step === 0} onClick={() => { setPlaying(false); setStep(0); }}>Restart</button>
                <button className="control" disabled={step === 0} onClick={() => { setPlaying(false); setStep(step - 1); }}>Previous hop</button>
                <button className="control" onClick={() => { if (step === lastStep) setStep(0); setPlaying(!playing); }}>{playing ? 'Pause' : 'Play route'}</button>
                <button className="control" disabled={step === lastStep} onClick={() => { setPlaying(false); setStep(step + 1); }}>Next hop</button>
                <label>Playback speed <select value={speed} onChange={(event) => setSpeed(Number(event.target.value))}>
                  <option value={1600}>Slow</option><option value={950}>Normal</option><option value={500}>Fast</option>
                </select></label>
              </div>
              <p>Illustration of the archived route. Playback timing is for reading the graph.</p>
            </div>
            <p>{routeEdges.length} hops · Offered rate {units(current.offered_rate)} GNNet units
              {bottleneck && <> · {proposedView ? 'Proposed' : 'Saved'} bottleneck {bottleneck.source} → {bottleneck.destination} at {units(bottleneck.capacity)} GNNet units</>}</p>
            {mode === 'Guided' && <div className="gnnet-terms"><NetworkTerm term="Hop"/><NetworkTerm term="Bottleneck"/><NetworkTerm term="Traffic demand"/></div>}
            <details><summary>Configured workload</summary><p>Mean packet size {units(current.packet_size)} in archived units.</p>
              <code>{current.workload}</code></details>
          </> : <p>No archived flow for this source and destination.</p>}
        </section>
      </div>
      <section className="workspace-card gnnet-card" aria-label="Component inspector" ref={inspector} tabIndex={-1}>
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
          if (entry) {
            select({ kind: 'link', id: entry.id });
            const key = edgeKey(peak.source, peak.destination);
            if (key !== direction) changeDirection(key);
          }
        }}>Inspect peak load</button>}
        {device && <div><h4>Router {device.name}</h4><p>Archived topology device</p>
          {Object.entries(device.attributes).map(([key, value]) => <p key={key}>{key} · {String(value)}</p>)}</div>}
        {link && <form onSubmit={(event) => { event.preventDefault(); void compare(); }}>
          <label>Link direction<select value={direction} disabled={locked} onChange={(e) => {
            if (e.target.value !== direction) changeDirection(e.target.value);
          }}>
            <option value={edgeKey(link.source, link.target)}>{link.source} → {link.target}</option>
            {link.reverse && <option value={edgeKey(link.target, link.source)}>{link.target} → {link.source}</option>}
          </select></label>
          {selectedDirection && <>
            <p>Capacity {units(selectedDirection.capacity)} GNNet units</p>
            <p>{pct(selectedDirection.offered_load_ratio)} offered load · {selectedDirection.flow_traversals} route traversals</p>
            <p>Archived outgoing port {String((link.source === selectedDirection.source ? link.forward : link.reverse)?.port ?? 'unknown')}</p>
          </>}
          <label>Proposed capacity (GNNet units)<input required type="number" min="0.000001" max="100000000" step="any"
            value={capacity} disabled={locked} onChange={(e) => { setCapacity(e.target.value); resetComparison(); }}/></label>
          <button className="action" type="submit" disabled={locked || !selectedDirection || !capacity}>
            {working ? 'Calculating…' : 'Compare capacity'}
          </button>
        </form>}
        {mode === 'Guided' && <div className="gnnet-terms"><NetworkTerm term="Router"/><NetworkTerm term="Capacity"/><NetworkTerm term="Offered load"/></div>}
        <details className="disclosure"><summary>Structure and provenance</summary>
          <p>{analysis?.strong_components.length ?? '…'} strongly connected components · {analysis?.physical_bridges.length ?? '…'} undirected bridges</p>
          <p>{document.provenance.dataset} · Training-domain example · Scenario {document.provenance.scenario}</p>
          <p>{document.provenance.archive}</p><p>Routing file {document.provenance.routing}</p>
          <p>Explicit routes stored. FRR translation requires a separate routing check.</p>
        </details>
      </section>
    </div>
    {mode === 'Advanced' && <GnnetAnalysis document={document} analysis={analysis} source={source} target={target}
      locked={locked} chooseFlow={chooseFlow}/>}
    {mode === 'Research' && <section className="workspace-card gnnet-card" aria-label="Network research evidence">
      <h3>Evidence for this revision</h3>
      <dl className="gnnet-facts"><dt>Calculated</dt><dd>Directed offered load, shared routes and route bottlenecks from the supplied configuration.</dd>
        <dt>Predicted</dt><dd>Provisional simulator estimates from four local checkpoints for compatible archived flows.</dd>
        <dt>Measured</dt><dd>No lab measurements are attached to this GNNet revision.</dd>
        <dt>Dataset partition</dt><dd>{document.provenance.partition}</dd>
        <dt>Source configuration SHA-256</dt><dd><code>{document.provenance.configuration_sha256}</code></dd></dl>
      {!review && <p>Compare a capacity change to request estimates for the selected flow.</p>}
    </section>}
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
            provisional_network_estimates: networkForecast ?? null, alternatives,
          })}>Export comparison</button>
        </div>
      </div>
      <div className="gnnet-summary"><span><b>{pct(review.baseline.offered_load_ratio)}</b> saved offered load</span>
        <span><b>{pct(review.proposed.offered_load_ratio)}</b> proposed offered load</span>
        <span><b>{review.affected_flows.length}</b> flows using this direction</span>
        <span><b>0</b> route changes</span><span><b>0</b> reachability changes</span></div>
      <div className="gnnet-impact" aria-label="Calculated cause and effect">
        <p>{units(review.baseline.offered_rate)} GNNet units of demand still cross this link. Its capacity changes from <strong>{units(review.baseline.capacity)}</strong> to <strong>{units(review.proposed.capacity)}</strong>.</p>
        <div className="gnnet-load-chart" aria-label="Link load with capacity threshold">
          {(['baseline', 'proposed'] as const).map((side) => {
            const value = review[side].offered_load_ratio;
            return <div className="gnnet-load-row" key={side}>
              <span>{side === 'baseline' ? 'Saved' : 'Proposed'}</span>
              <div className="gnnet-load-track" aria-hidden="true">
                <div className={value > 1 ? 'over-capacity' : ''} style={{ width: pct(value / loadScale) }}/>
                <i style={{ left: pct(1 / loadScale) }}/>
              </div><strong>{pct(value)}</strong>
            </div>;
          })}
        </div>
        <p>The line marks 100% of capacity. {review.proposed.offered_load_ratio > 1
          ? 'Demand exceeds the proposed capacity. Increase capacity or reduce demand to bring the offered load below 100%.'
          : 'The proposed capacity can accommodate the configured offer on this link.'}</p>
      </div>
      <details><summary>Inspect affected flows</summary><ul className="gnnet-affected">
        {review.affected_flows.map((flow) => <li key={edgeKey(flow.source, flow.target)}>
          <button className="control" disabled={locked} onClick={() => chooseFlow(flow.source, flow.target)}>
            {flow.source} → {flow.target}</button> Bottleneck {units(flow.before_bottleneck)} → {units(flow.proposed_bottleneck)}
        </li>)}</ul></details>
      <h4>Provisional research estimates</h4>
      <p>Estimate delay, delay variance and loss using four local checkpoints. Forecasts apply to matching archived configurations and routes of up to six hops, subject to capacity and load checks.</p>
      <p>Qualified uncertainty, queue and port outcomes, and receiver goodput are unavailable for these forecasts.</p>
      <div className="option-group">
        <button className="control" disabled={locked || !current?.offered_rate} onClick={() => void estimate('flow')}>
          {estimating === 'flow' ? 'Estimating selected flow…' : 'Estimate selected flow'}
        </button>
        <button className="control" disabled={locked} onClick={() => void estimate('network')}>
          {estimating === 'network' ? 'Estimating network flows…' : 'Estimate supported network flows'}
        </button>
      </div>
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
      {networkForecast && <GnnetForecastSummary data={networkForecast} source={source} target={target}
        chooseFlow={chooseFlow} locked={locked}/>}
    </section>}
    <section className="workspace-card gnnet-card" aria-label="Saved capacity alternatives">
      <details className="disclosure"><summary>Compare capacity alternatives</summary>
        <p>Alternatives are saved to this project revision and included in the comparison export.</p>
        {alternativesLoading && <p>Loading saved alternatives…</p>}
        {alternativeError && <p role="alert">{alternativeError}</p>}
        {review && <form className="gnnet-alternative-form" onSubmit={(event) => {
          event.preventDefault(); void saveAlternative();
        }}>
          <label>Alternative name<input required maxLength={60} value={alternativeName} disabled={locked}
            onChange={(event) => setAlternativeName(event.target.value)}/></label>
          <button className="control" disabled={locked || alternativesLoading || !alternativeName.trim()
            || alternatives.some((item) => item.name === alternativeName.trim())}>Keep alternative</button>
        </form>}
        {alternatives.length > 0 && <div className="table-scroll"><table aria-label="Capacity alternatives">
          <thead><tr><th>Alternative</th><th>Directed link</th><th>Proposed capacity</th><th>Saved → proposed load</th><th>Flows using link</th></tr></thead>
          <tbody>{alternatives.map((alternative) => {
            const { name, review: item } = alternative;
            return <tr key={name}>
            <th scope="row"><button type="button" className="control" disabled={locked} onClick={() => openAlternative(alternative)}
              aria-label={`Open ${name}`}>{name}</button></th><td>{item.proposed.source} → {item.proposed.destination}</td>
            <td>{units(item.proposed.capacity)}</td><td>{pct(item.baseline.offered_load_ratio)} → {pct(item.proposed.offered_load_ratio)}</td>
            <td>{item.affected_flows.length}</td>
          </tr>;
          })}</tbody>
        </table></div>}
        {!review && !alternativesLoading && alternatives.length === 0 && !alternativeError &&
          <p>Compare a capacity change to save your first alternative.</p>}
      </details>
    </section>
  </div>;
}
