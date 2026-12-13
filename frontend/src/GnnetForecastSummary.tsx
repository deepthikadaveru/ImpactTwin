import { useMemo, useState } from 'react';

export type Estimate = { baseline: number; proposed: number; delta: number };
type FlowEstimate = { source: string; target: string; targets: Record<string, Estimate> };
export type NetworkForecast = {
  active_flows: number;
  estimated_flows: number;
  abstentions: { source: string; target: string; hops: number }[];
  outputs: { architecture: string; checkpoint_sha256: string; initialization_seed: number | null;
    tier: number; epoch: number | null; flows: FlowEstimate[] }[];
};
export const targets = {
  delay: 'Mean delay (simulator time units)',
  delay_variance: 'Delay variance (squared time units)',
  drop_fraction: 'Packet loss (fraction)',
};
const number = (value: number) => value.toPrecision(4);

export default function GnnetForecastSummary({ data, source, target, chooseFlow, locked }: {
  data: NetworkForecast; source: string; target: string; chooseFlow: (a: string, b: string) => void; locked: boolean;
}) {
  const [architecture, setArchitecture] = useState(data.outputs[0].architecture);
  const [metric, setMetric] = useState<keyof typeof targets>('delay');
  const model = data.outputs.find((item) => item.architecture === architecture)!;
  const selected = model.flows.find((flow) => flow.source === source && flow.target === target);
  const abstained = data.abstentions.find((flow) => flow.source === source && flow.target === target);
  const results = useMemo(() => data.outputs.map((output) => {
    const sums = output.flows.reduce((total, flow) => {
      const value = flow.targets[metric];
      return { baseline: total.baseline + value.baseline, proposed: total.proposed + value.proposed, delta: total.delta + value.delta };
    }, { baseline: 0, proposed: 0, delta: 0 });
    const count = output.flows.length;
    return { architecture: output.architecture, checkpoint_sha256: output.checkpoint_sha256,
      baseline: sums.baseline / count, proposed: sums.proposed / count, delta: sums.delta / count };
  }), [data.outputs, metric]);
  const largest = useMemo(() => model.flows.filter((flow) => flow.targets[metric].delta !== 0)
    .sort((a, b) => Math.abs(b.targets[metric].delta) - Math.abs(a.targets[metric].delta)).slice(0, 10), [model.flows, metric]);

  return <section aria-label="Network-wide provisional estimates">
    <h4>Network-wide results</h4>
    <p>{data.estimated_flows.toLocaleString()} of {data.active_flows.toLocaleString()} active flows estimated per architecture.
      {data.abstentions.length > 0 && <> {data.abstentions.length.toLocaleString()} exceed the fitted six-hop limit.</>}</p>
    <label>Compare metric<select value={metric} onChange={(event) => setMetric(event.target.value as keyof typeof targets)}>
      {Object.entries(targets).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
    </select></label>
    <div className="table-scroll"><table aria-label="Provisional network estimates by architecture">
      <thead><tr><th>Architecture</th><th>Saved mean</th><th>Proposed mean</th><th>Mean change</th></tr></thead>
      <tbody>{results.map((row) => <tr key={row.architecture}>
        <th scope="row" title={row.checkpoint_sha256}>{row.architecture}</th>
        <td>{number(row.baseline)}</td><td>{number(row.proposed)}</td><td>{number(row.delta)}</td>
      </tr>)}</tbody>
    </table></div>
    <p>Each covered flow contributes equally. Packet-loss means average the per-flow fractions.</p>
    <details><summary>Checkpoint provenance and prediction limits</summary>
      <p>Capacity-change accuracy and uncertainty remain unqualified. Estimates use curated GNNet routes within the configured load and six-hop limits.</p>
      <ul>{data.outputs.map((output) => <li key={output.architecture}>
        {output.architecture} · Seed {output.initialization_seed ?? 'unavailable'} · Tier {output.tier}
        {output.epoch !== null && ` · Epoch ${output.epoch}`}
        {' · SHA-256 '}<code>{output.checkpoint_sha256}</code>
      </li>)}</ul>
    </details>
    <label>Inspect architecture<select value={architecture} onChange={(event) => setArchitecture(event.target.value)}>
      {data.outputs.map((output) => <option key={output.architecture}>{output.architecture}</option>)}
    </select></label>
    <p>Selected flow {source} → {target}. {selected ? <>Saved {number(selected.targets[metric].baseline)} · Proposed {number(selected.targets[metric].proposed)} · Change {number(selected.targets[metric].delta)}</>
      : abstained ? <>Estimate withheld for a {abstained.hops}-hop route.</> : 'No active estimate for this pair.'}</p>
    {largest.length ? <details><summary>Inspect the largest estimated changes</summary>
      <div className="table-scroll"><table aria-label="Ranked flow estimates">
        <thead><tr><th>Flow</th><th>Saved</th><th>Proposed</th><th>Change</th></tr></thead>
        <tbody>{largest.map((flow) => {
          const row = flow.targets[metric];
          return <tr key={flow.source + ':' + flow.target}>
            <th scope="row"><button className="control" disabled={locked} onClick={() => chooseFlow(flow.source, flow.target)}>
              {flow.source} → {flow.target}</button></th><td>{number(row.baseline)}</td><td>{number(row.proposed)}</td><td>{number(row.delta)}</td>
          </tr>;
        })}</tbody>
      </table></div>
    </details> : <p>This checkpoint estimated zero change for this metric on every covered flow.</p>}
    {data.abstentions.length > 0 && <details><summary>Inspect routes outside the fitted hop range</summary>
      <ul className="gnnet-affected">{data.abstentions.map((flow) => <li key={flow.source + ':' + flow.target}>
        <button className="control" disabled={locked} onClick={() => chooseFlow(flow.source, flow.target)}>
          {flow.source} → {flow.target}</button> {flow.hops} hops
      </li>)}</ul>
    </details>}
  </section>;
}
