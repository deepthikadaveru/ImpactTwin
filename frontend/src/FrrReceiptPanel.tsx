import { useState } from 'react';
import { api } from './api';
import type { StudioDocument } from './studioTypes';

type FlowLoss = {source: string; target: string; drop_fraction: number | null};
type Receivers = FlowLoss & {receiver_mbps: number; packets: number; lost_packets: number};
type Receipt = {baseline: Receivers[]; proposed: Receivers[]; duration_seconds: number};
type TwinLoss = {baseline: FlowLoss[]; proposed: FlowLoss[]; assumptions: {duration_seconds: number}};
const pairKey = (flow: FlowLoss) => JSON.stringify([flow.source, flow.target]);
const indexed = <T extends FlowLoss,>(rows: T[]) => new Map(rows.map(row => [pairKey(row), row]));
const format = (value: number) => Number(value.toPrecision(5)).toLocaleString();

export default function FrrReceiptPanel({baseline, proposed, configurationKey, simulation}: {
  baseline: StudioDocument; proposed: StudioDocument; configurationKey: string; simulation?: TwinLoss;
}) {
  const [review, setReview] = useState<{key: string; receipt: Receipt}>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const receipt = review?.key === configurationKey ? review.receipt : undefined;

  async function importReceipt(file?: File) {
    if (!file || busy) return;
    setBusy(true);
    setError('');
    setReview(undefined);
    try {
      if (file.size > 2_000_000) throw Error('The receipt exceeds 2 MB.');
      const result = await api<Receipt>('/api/studio/projects/tools/paired-frr-receipt', {
        method: 'POST', body: JSON.stringify({baseline, proposed, receipt: JSON.parse(await file.text())}),
      });
      setReview({key: configurationKey, receipt: result});
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const after = indexed(receipt?.proposed ?? []);
  const matched = (receipt?.baseline ?? []).flatMap(row => {
    const proposedRow = after.get(pairKey(row));
    return proposedRow ? [[row, proposedRow] as const] : [];
  });
  const comparable = receipt && simulation?.assumptions.duration_seconds === receipt.duration_seconds;
  const simulatedBefore = indexed(comparable ? simulation!.baseline : []);
  const simulatedAfter = indexed(comparable ? simulation!.proposed : []);
  const errors = matched.flatMap(([before, proposedRow]) => {
    const a = simulatedBefore.get(pairKey(before))?.drop_fraction;
    const b = simulatedAfter.get(pairKey(before))?.drop_fraction;
    if (a == null || b == null || before.drop_fraction == null || proposedRow.drop_fraction == null) return [];
    return [Math.abs((b - a) - (proposedRow.drop_fraction - before.drop_fraction)) * 100];
  });

  return <div className="pc-change-summary">
    <label>Import FRRouting receiver receipt<input type="file" accept=".json,application/json" disabled={busy}
      onChange={event => {
        const file = event.currentTarget.files?.[0];
        event.currentTarget.value = '';
        void importReceipt(file);
      }}/></label>
    {busy && <p role="status">Checking both configuration fingerprints and packet counters…</p>}
    {error && <p role="alert">{error}</p>}
    {review && !receipt && <p>The configuration changed. Import a matching receipt to compare it.</p>}
    {receipt && <section aria-label="Imported FRRouting receiver evidence">
      <p>Both configuration fingerprints match. Operator-imported evidence for a {receipt.duration_seconds} s workload.
        Authentication of the external measurement is pending.</p>
      <p>{matched.length} matched flows · {receipt.baseline.length} original active · {receipt.proposed.length} proposed active.</p>
      <div className="pc-main-table"><table><thead><tr><th>Flow</th><th>Receiver goodput (Mb/s)</th><th>Datagram loss (%)</th></tr></thead>
        <tbody>{matched.map(([a, b]) => <tr key={pairKey(a)}><th>{a.source} → {a.target}</th>
          <td>{format(a.receiver_mbps)} → {format(b.receiver_mbps)}</td>
          <td>{format(100 * a.drop_fraction!)} → {format(100 * b.drop_fraction!)}</td></tr>)}</tbody>
      </table></div>
      <p>{errors.length ? `Packet-twin versus FRR loss-change MAE ${format(errors.reduce((sum, x) => sum + x, 0) / errors.length)} pp over ${errors.length}/${matched.length} matched flows.`
        : 'Loss-change scoring requires a packet-twin result for the same states and workload duration.'}</p>
      <small>Receiver observations cover UDP goodput and loss. One-way delay and GNN accuracy are unqualified here.</small>
    </section>}
  </div>;
}
