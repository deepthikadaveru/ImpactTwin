import { useEffect, useState } from 'react';
import { ArrowRight, CircleAlert, GitCompareArrows, Radio, Route, ShieldCheck } from 'lucide-react';
import { api } from './api';
import './change-workspace.css';

type Link = { source: string; target: string; link_id: string };
export type Topology = { name: string; nodes: { id: string }[]; links: Link[] };
type RouteState = { metric: number | null; next_hops: string[]; edges?: [string, string][] };
type Traffic = {
  offered_bps: number; receiver_goodput_bps: number; receiver_window_seconds: number;
  receiver_payload_bytes: number; datagram_loss_rate: number; configured_cap_bps: number | null;
  qdisc_delta: { drops: number; overlimits: number }; qdisc: string;
};
type Phase = {
  phase: string;
  cost: number | null;
  calculated: Record<string, RouteState>;
  installed: { routes: Record<string, RouteState>; poll_elapsed_seconds: number; link_admin_up?: Record<string, boolean> };
  measured: { rtt_ms: number | null; received: number; transmitted: number; samples_ms: number[] };
  traffic?: Traffic;
};
export type Trial = {
  action: string; repetition: number; restoration_verified: boolean; phases: Phase[];
  run_id: string; started_at: string; origin?: string; restored_reachability?: Record<string, boolean>;
};
export type Evidence = {
  source: string; destination: string; target: string; trials: Trial[]; restoration_pending: boolean;
  prediction?: { status: string; reasons: string[]; simulator_development: Record<string, {
    checkpoint: string; mae: number; archive_coverage: number; nominal_archive_coverage: number;
    radius_raw_simulator_units: number;
  }> | null };
};

const names: Record<string, string> = { baseline: 'Baseline', changed: 'Intervention', restored: 'Restored' };
const actions: Record<string, string> = { sham: 'Sham control', ospf_cost_change: 'Raise R1 eth1 cost', link_failure: 'R1–R2 link failure',
  bandwidth_change: 'Cap R1 → R2 bandwidth', traffic_change: 'Increase UDP demand', bandwidth_and_traffic: 'Bandwidth cap and UDP demand' };
const point: Record<string, [number, number]> = { r1: [64, 136], r2: [191, 54], r3: [191, 216], r4: [352, 136], r5: [487, 136] };
const rtt = (value: number | null | undefined) => value == null ? 'Unavailable' : `${value.toFixed(3)} ms`;
const edgeId = (a: string, b: string) => [a, b].sort().join('/');
const getEdges = (phase: Phase | undefined, flow: string) =>
  new Set(phase?.calculated[flow]?.edges?.map(([a, b]) => edgeId(a, b)) ?? []);

function RttPlot({ phases }: { phases: Phase[] }) {
  const samples = phases.flatMap((phase) => phase.measured.samples_ms);
  if (!samples.length) return null;
  const maximum = Math.max(...samples, .01);
  const colors: Record<string, string> = { baseline: '#526479', changed: '#a94922', restored: '#08796d' };
  return <figure className="rtt-plot">
    <svg viewBox="0 0 510 148" role="img" aria-label="Measured ICMP RTT samples by phase on a shared millisecond scale">
      {[0, .5, 1].map((tick) => <g key={tick}>
        <line x1="56" x2="504" y1={115 - tick * 98} y2={115 - tick * 98} stroke="#d9e3eb"/>
        <text x="49" y={119 - tick * 98} textAnchor="end">{(maximum * tick).toFixed(2)}</text>
      </g>)}
      {phases.map((phase, i) => <g key={phase.phase}>
        <text x={127 + i * 150} y="140" textAnchor="middle">{names[phase.phase]}</text>
        {phase.measured.samples_ms.map((value, index, series) =>
          <circle key={index} cx={69 + i * 150 + 116 * index / Math.max(1, series.length - 1)}
            cy={115 - value / maximum * 98} r="2.8" fill={colors[phase.phase]} />)}
      </g>)}
    </svg>
    <figcaption>Each point is one received ICMP reply. Vertical scale in milliseconds.</figcaption>
  </figure>;
}

export const trialKey = (trial: Trial) => [trial.run_id, trial.action, trial.repetition].join(':');

export default function ChangeWorkspace({ topology, initialTrial }: { topology: Topology | null; initialTrial?: string }) {
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [trialIndex, setTrialIndex] = useState(0);
  const [phaseIndex, setPhaseIndex] = useState(0);
  const [flow, setFlow] = useState('r1:r5');
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    api<Evidence | null>('/api/lab/trials', { signal: controller.signal })
      .then((response) => {
        setEvidence(response);
        if (initialTrial && response) {
          const index = response.trials.findIndex((trial) => trialKey(trial) === initialTrial);
          if (index >= 0) setTrialIndex(index);
        }
      })
      .catch((reason: Error) => { if (!controller.signal.aborted) setError(reason.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [refresh, initialTrial]);

  const trial = evidence?.trials[trialIndex];
  const current = trial?.phases[phaseIndex];
  const baseline = trial?.phases[0];
  const changed = trial?.phases.find((phase) => phase.phase === 'changed');
  const beforeEdges = getEdges(baseline, flow);
  const currentEdges = getEdges(current, flow);
  const proposedEdges = getEdges(changed, flow);
  const impact = new Set([...beforeEdges, ...proposedEdges].filter((edge) =>
    changed && beforeEdges.has(edge) !== proposedEdges.has(edge)));
  const affectedNodes = new Set([...impact].flatMap((edge) => edge.split('/')));
  const route = current?.installed.routes[flow];
  const originalHops = baseline?.installed.routes[flow]?.next_hops.length;
  const changedHops = changed?.installed.routes[flow]?.next_hops.length;
  const changedFlows = Object.keys(changed?.installed.routes ?? {}).filter((key) =>
    JSON.stringify(baseline?.installed.routes[key]) !== JSON.stringify(changed?.installed.routes[key]));
  const probeMatchesFlow = flow === `${evidence?.source}:${evidence?.destination}`;

  return <div className="change-workspace">
    <div className="change-toolbar">
      <div><div className="change-kicker"><GitCompareArrows size={15}/> CHANGE REVIEW</div>
        <h2>{evidence ? 'Lab intervention evidence' : 'Isolated FRR topology'}</h2>
        <p>{topology ? `${topology.nodes.length} routers · ${topology.links.length} configured links` : 'Topology unavailable'}
          {trial?.origin === 'archive' && ' · Archived lab recording'}</p>
      </div>
      <button className="control" onClick={() => setRefresh(refresh + 1)} disabled={loading}>Refresh evidence</button>
    </div>
    {loading && <p role="status" className="change-message">Loading lab evidence…</p>}
    {error && <p role="alert" className="change-message concern"><CircleAlert size={16}/> {error}</p>}
    {!loading && !error && !evidence && <p className="change-message">No automated trial evidence has been collected on this instance.</p>}
    {evidence?.restoration_pending && <p role="alert" className="change-message concern"><CircleAlert size={16}/> Restoration verification is pending.</p>}
    {evidence && <div className="change-controls">
      <label>Trial<select value={trialIndex} onChange={(event) => { setTrialIndex(Number(event.target.value)); setPhaseIndex(0); }}>
        {evidence.trials.map((item, index) => <option key={index} value={index}>
          {item.repetition} · {actions[item.action] ?? item.action}{item.action === 'sham' ? ` (${item.run_id})` : ''}
        </option>)}
      </select></label>
      <label>Directed route<select value={flow} onChange={(event) => setFlow(event.target.value)}>
        {Object.keys(baseline?.calculated ?? {}).map((key) => <option key={key} value={key}>{key.toUpperCase().replace(':', ' → ')}</option>)}
      </select></label>
      <fieldset className="change-phases"><legend>Phase</legend>
        {trial?.phases.map((item, index) => <button type="button" key={item.phase} aria-pressed={index === phaseIndex}
          onClick={() => setPhaseIndex(index)}>{names[item.phase]}</button>)}
      </fieldset>
    </div>}
    <div className="change-grid">
      <section className="change-canvas" aria-labelledby="topology-heading">
        <header><h3 id="topology-heading">Route topology</h3><span>Single OSPF area</span></header>
        {topology ? <svg viewBox="0 0 550 270" role="img" aria-labelledby="topology-svg-title">
          <title id="topology-svg-title">Selected route through the five-router lab. Route details are listed alongside the map.</title>
          {topology.links.map((link) => {
            const a = point[link.source], b = point[link.target];
            const edge = edgeId(link.source, link.target);
            const failed = edge === 'r1/r2' && current?.installed.link_admin_up?.r1 === false;
            const drops = edge === 'r1/r2' ? current?.traffic?.qdisc_delta.drops : undefined;
            return a && b && <g key={link.link_id}>
              {drops != null && drops > 0 && <line className="queue-overlay" x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]}/>}
              <line data-state={failed ? 'link-down' : undefined}
                className={`wire ${currentEdges.has(edge) ? 'in-route' : ''} ${impact.has(edge) ? 'affected' : ''} ${failed ? 'link-down' : ''}`}
                x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]}/>
            </g>;
          })}
          {topology.nodes.map(({ id }) => point[id] && <g key={id} className={affectedNodes.has(id) ? 'changed-router' : ''}>
            <rect x={point[id][0] - 23} y={point[id][1] - 18} width="46" height="36" rx="8"/>
            <text x={point[id][0]} y={point[id][1] + 4} textAnchor="middle">{id.toUpperCase()}</text>
          </g>)}
        </svg> : <p className="change-message">No topology to display.</p>}
        <div className="change-legend"><span><i/> Configured link</span><span><i className="route-line"/> Calculated route</span>
          <span><i className="affected-line current-line"/> Changed link in route</span><span><i className="affected-line"/> Changed link outside route</span>
          {!!current?.traffic?.qdisc_delta.drops && <span><i className="queue-line"/> R1 eth1 observed queue drops</span>}
        </div>
      </section>
      <section className="change-inspector" aria-labelledby="route-heading">
        <h3 id="route-heading"><Route size={17}/> Route evidence</h3>
        {current ? <>
          <p className="change-emphasis">{flow.replace(':', ' → ').toUpperCase()}</p>
          <dl>
            <dt>{evidence?.target} outgoing cost</dt><dd>{current.cost ?? 'Interface down'}</dd>
            <dt>Calculated metric</dt><dd>{current.calculated[flow]?.metric ?? 'Unavailable'}</dd>
            <dt>Installed FRR metric</dt><dd>{route?.metric ?? 'Unavailable'}</dd>
            <dt>Installed next hops</dt><dd>{route?.next_hops.join(', ') || 'Unavailable'}</dd>
            <dt>Changed directed routes</dt><dd>{changed ? changedFlows.length : 'Unavailable'}</dd>
          </dl>
          {current.installed.link_admin_up?.r1 === false && <p role="status">R1–R2 is administratively down at both ends.</p>}
          {originalHops != null && changedHops != null && originalHops !== changedHops &&
            <p>{originalHops} → {changedHops} installed next hops. Traffic distribution and congestion on the remaining paths are unknown.</p>}
          <p className="restore-status"><ShieldCheck size={16}/>{trial.restoration_verified ? 'Full baseline verified after restoration' : 'Restoration unverified'}</p>
        </> : <p>Select a recorded trial phase to compare calculated and installed routes.</p>}
      </section>
    </div>
    <section className="change-evidence">
      <h3><Radio size={17}/> Measured ICMP RTT</h3>
      {probeMatchesFlow && trial?.phases.length ? <><div className="phase-values">
        {trial.phases.map((phase) => <div key={phase.phase}><span>{names[phase.phase]}</span>
          <strong>{rtt(phase.measured.rtt_ms)}</strong>
          <small>{phase.measured.received}/{phase.measured.transmitted} replies</small></div>)}
      </div><RttPlot phases={trial.phases}/></> : <p>No phased ICMP measurements for the selected route.</p>}
      <p>Short trials characterize routing and observed RTT. They do not establish a latency improvement.</p>
      {evidence?.prediction && <>
        <p className="prediction-state"><ArrowRight size={15}/> Prediction abstained. {evidence.prediction.reasons.join(' ')}</p>
        {evidence.prediction.simulator_development && <details className="simulator-evidence">
          <summary>GNNet simulator validation evidence</summary>
          {Object.entries(evidence.prediction.simulator_development).map(([target, item]) => <p key={target}>
            {target === 'delay_variance' ? 'Delay variance' : 'Delay'} ({item.checkpoint.split(':')[0]}). MAE {item.mae.toFixed(4)}, interval radius {item.radius_raw_simulator_units.toFixed(3)} in simulator target units.
            {' '}{(item.archive_coverage * 100).toFixed(1)}% archive coverage at {(item.nominal_archive_coverage * 100).toFixed(0)}% nominal.
          </p>)}
        </details>}
      </>}
    </section>
    {trial?.phases.some((phase) => phase.traffic) && <section className="change-evidence multiprobe">
      <h3><Radio size={17}/> Measured R1 → R2 receiver goodput and queue counters</h3>
      <div className="phase-values">
        {trial.phases.map(({ phase, traffic }) => traffic && <div key={phase}>
          <span>{names[phase]}</span>
          <strong>{(traffic.receiver_goodput_bps / 1_000_000).toFixed(2)} Mb/s</strong>
          <small>{traffic.receiver_payload_bytes.toLocaleString()} receiver payload bytes / {traffic.receiver_window_seconds.toFixed(2)} s</small>
          <small>Configured offer {(traffic.offered_bps / 1_000_000).toFixed(0)} Mb/s · {traffic.configured_cap_bps ? `${traffic.configured_cap_bps / 1_000_000} Mb/s cap` : 'Unshaped'}</small>
          <small>Datagrams lost {(traffic.datagram_loss_rate * 100).toFixed(1)}%</small>
          <small>R1 eth1 queue drops {traffic.qdisc_delta.drops.toLocaleString()} · overlimits {traffic.qdisc_delta.overlimits.toLocaleString()}</small>
        </div>)}
      </div>
      <p>Receiver payload rate uses the receiver’s full window. Queue counters are measured on R1 eth1 during that UDP probe. The ICMP route above is a separate observation.</p>
    </section>}
  </div>;
}
