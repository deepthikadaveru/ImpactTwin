import { useEffect, useState } from 'react';
import { api } from './api';

type Epoch = { stage: number; epoch: number; updates: number; learning_rate: number; training_loss: number;
  development_mae: Record<string, number>; failed_gates: Record<string, string[]> };
type Report = { status: string; stage: number; epoch: number; cursor: number; completed_tiers: number;
  unique_paths: number; path_exposures: number;
  unique_scenarios: number; routing_pairs: number; published_at: string;
  resources: { wall_seconds: number; peak_ram_bytes: number | null };
  arms: Record<string, { curve: Epoch[]; selected: Epoch | null }> };
type Progress = { seeds: { seed: number; report: Report | null }[];
  last_event: { seed?: number; stage?: number; worker_pid?: number; stop?: string; advanced_after_stage?: number } | null;
  tier5_boundary: { status: 'matched_tier5_complete' | 'archive_boundary_pause'; remaining_archive_visits: number;
    shared_gate_would_advance: boolean | null } | null;
  independent_report_available: boolean };
const fmt = (n: number) => n.toLocaleString();

export default function CampaignProgress() {
  const [progress, setProgress] = useState<Progress>();
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    const signal = new AbortController();
    let timer: number | undefined;
    const refresh = async () => {
      try {
        if (!document.hidden) {
          setProgress(await api<Progress>('/api/research/gnnet-comparison', { signal: signal.signal }));
          setUnavailable(false);
        }
      } catch {
        if (!signal.signal.aborted) setUnavailable(true);
      } finally {
        if (!signal.signal.aborted) timer = window.setTimeout(refresh, 20_000);
      }
    };
    void refresh();
    return () => { signal.abort(); window.clearTimeout(timer); };
  }, []);
  return <section className="workspace-card gnnet-card" aria-label="Matched GNNet campaign">
    <h2>Matched GNNet campaign</h2>
    <p>Epoch summaries from the local worker. Counts describe data exposure, and worker IDs come from the supervisor journal.</p>
    {unavailable && <p role="status">The latest refresh failed. Any values shown are from the previous response.</p>}
    {!progress && !unavailable && <p role="status">Reading published training summaries…</p>}
    {progress?.tier5_boundary ? <p>{progress.tier5_boundary.status === 'matched_tier5_complete'
      ? `Both seeds completed Tier 5. Shared quality gate ${progress.tier5_boundary.shared_gate_would_advance ? 'passed' : 'failed'}. Tier 6 approval is pending.`
      : `Tier 5 paused with ${fmt(progress.tier5_boundary.remaining_archive_visits)} archive visits remaining. The shared gate is pending.`}</p> :
      progress?.last_event?.stop ? <p>Supervisor stopped · {progress.last_event.stop.replaceAll('_', ' ')}</p> :
      progress?.last_event?.worker_pid ? <p>Last worker launch · PID {progress.last_event.worker_pid} · Seed {progress.last_event.seed} · Stage {(progress.last_event.stage ?? 0) + 1}</p> : null}
    {progress?.seeds.map(({ seed, report }) => <details className="disclosure" key={seed}>
      <summary>Seed {seed} · {report ? report.status.replaceAll('_', ' ') : 'Awaiting first publication'}</summary>
      {report && <>
        <p>{fmt(report.unique_paths)} distinct paths · {fmt(report.path_exposures)} presentations · {fmt(report.unique_scenarios)} scenarios · {report.routing_pairs} routing pairs</p>
        <p>{report.completed_tiers} completed tiers.
          {!!(report.epoch || report.cursor) && <> Tier {report.stage + 1}, {report.epoch} completed epochs, archive cursor {fmt(report.cursor)}.</>}
          {' '}Published {new Date(report.published_at).toLocaleString()}.</p>
        <p>Latest measured slice {report.resources.wall_seconds.toFixed(1)} s
          {report.resources.peak_ram_bytes && <> · Peak memory {(report.resources.peak_ram_bytes / 2 ** 20).toFixed(0)} MiB</>}</p>
        <div className="table-scroll"><table>
          <thead><tr><th>Architecture</th><th>Updates</th><th>Training loss</th><th>Delay MAE</th>
            <th>Variance MAE</th><th>Loss MAE</th><th>LR</th><th>Failed gates</th></tr></thead>
          <tbody>{Object.entries(report.arms).flatMap(([name, arm]) => {
            const row = arm.curve.at(-1);
            return row ? <tr key={name}><th>{name}</th><td>{fmt(row.updates)}</td><td>{row.training_loss.toFixed(4)}</td>
              {['delay', 'delay_variance', 'drop_fraction'].map((target) => <td key={target}>{row.development_mae[target]?.toPrecision(4) ?? '—'}</td>)}
              <td>{row.learning_rate}</td><td>{Object.values(row.failed_gates).flat().length}</td></tr> : [];
          })}</tbody>
        </table></div>
        {Object.entries(report.arms).filter(([, arm]) => arm.curve.length > 0).map(([name, arm]) =>
          <details key={name}><summary>{name} epoch history{arm.selected ? ` · selected tier ${arm.selected.stage + 1}, epoch ${arm.selected.epoch}` : ''}</summary>
            <div className="table-scroll"><table>
              <thead><tr><th>Stage</th><th>Epoch</th><th>Loss</th><th>Delay MAE</th><th>Variance MAE</th><th>Loss MAE</th></tr></thead>
              <tbody>{arm.curve.map((row) => <tr key={row.stage + ':' + row.epoch}>
                <td>{row.stage + 1}</td><td>{row.epoch}</td><td>{row.training_loss.toFixed(4)}</td>
                {['delay', 'delay_variance', 'drop_fraction'].map((target) => <td key={target}>{row.development_mae[target]?.toPrecision(4) ?? '—'}</td>)}
              </tr>)}</tbody>
            </table></div>
          </details>)}
      </>}
    </details>)}
    {progress && <p>{progress.independent_report_available ? 'Independent development report published locally.' :
      'Independent development report pending.'}</p>}
  </section>;
}
