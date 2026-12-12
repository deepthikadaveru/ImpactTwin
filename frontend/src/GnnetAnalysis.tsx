import { useMemo, useState } from 'react';
import type { GnnetDocument } from './studioTypes';

const glossary = {
  Router: 'A device that forwards packets toward their destination.',
  'Traffic demand': 'The rate that senders are configured to offer to the network. It can exceed what a link can carry.',
  Capacity: 'The configured rate limit of a link in one direction.',
  'Offered load': 'The combined offered rate of flows crossing a directed link, divided by that link’s capacity.',
  Bottleneck: 'For an archived route, the directed link with the smallest configured capacity. Other flows can share it.',
  Hop: 'One directed connection traversed between successive routers.',
  Reachability: 'In this view, whether the directed topology contains any path between two routers.',
} as const;

export function NetworkTerm({ term }: { term: keyof typeof glossary }) {
  return <details className="gnnet-term"><summary>{term}</summary><p>{glossary[term]}</p></details>;
}

type Resilience = { strong_components: string[][]; physical_bridges: string[][]; physical_articulations: string[] };
const pair = (a: string, b: string) => JSON.stringify([a, b]);

export default function GnnetAnalysis({ document, analysis, source, target, locked, chooseFlow }: {
  document: GnnetDocument; analysis?: Resilience; source: string; target: string; locked: boolean;
  chooseFlow: (source: string, target: string) => void;
}) {
  const [view, setView] = useState<'traffic' | 'reachability' | 'resilience'>('traffic');
  const flows = useMemo(() => new Map(document.flows.map((flow) => [pair(flow.route[0], flow.route.at(-1)!), flow])),
    [document.flows]);
  const reachability = useMemo(() => {
    if (view !== 'reachability') return;
    const adjacency = new Map(document.nodes.map(({ id }) => [id, [] as string[]]));
    for (const link of document.links) {
      adjacency.get(link.source)?.push(link.target);
      if (link.reverse) adjacency.get(link.target)?.push(link.source);
    }
    return new Map(document.nodes.map(({ id }) => {
      const reachable = new Set([id]);
      for (const current of reachable) {
        for (const next of adjacency.get(current) ?? []) reachable.add(next);
      }
      return [id, reachable];
    }));
  }, [document.links, document.nodes, view]);
  const maxRate = useMemo(() => document.flows.reduce((max, flow) => Math.max(max, flow.offered_rate), 0), [document.flows]);
  return <section className="workspace-card gnnet-card gnnet-analysis" aria-label="Advanced network analysis">
    <h3>Network analysis</h3>
    <div className="option-group" role="group" aria-label="Analysis view">
      <button className="control" aria-pressed={view === 'traffic'} onClick={() => setView('traffic')}>Traffic matrix</button>
      <button className="control" aria-pressed={view === 'reachability'} onClick={() => setView('reachability')}>Reachability</button>
      <button className="control" aria-pressed={view === 'resilience'} onClick={() => setView('resilience')}>Resilience</button>
    </div>
    {view === 'resilience' ? <div>
      <p>Physical bridges and articulation routers disconnect the undirected topology if removed. Directed reachability uses a separate calculation.</p>
      {analysis ? <dl className="gnnet-facts">
        <dt>Mutually reachable groups</dt><dd>{analysis.strong_components.length}</dd>
        <dt>Physical bridges</dt><dd>{analysis.physical_bridges.map((link) => link.join(' ↔ ')).join(', ') || 'None'}</dd>
        <dt>Articulation routers</dt><dd>{analysis.physical_articulations.join(', ') || 'None'}</dd>
      </dl> : <p>Structure results are unavailable until network analysis loads.</p>}
    </div> : <>
      <p>{view === 'traffic'
        ? 'Rows send to columns. Darker cells indicate higher offered rates. Select a pair to highlight its archived route.'
        : 'Rows send to columns. Yes means that the directed topology has a path. Select a pair to check its archived route.'}</p>
      <div className="table-scroll gnnet-matrix" tabIndex={0} role="region" aria-label={view === 'traffic' ? 'Traffic matrix scroll area' : 'Reachability matrix scroll area'}>
        <table aria-label={view === 'traffic' ? 'Configured traffic matrix' : 'Directed topology reachability matrix'}>
          <thead><tr><th scope="col">From / to</th>{document.nodes.map((node) => <th scope="col" key={node.id}>{node.name}</th>)}</tr></thead>
          <tbody>{document.nodes.map((from) => <tr key={from.id}><th scope="row">{from.name}</th>{document.nodes.map((to) => {
            const rate = flows.get(pair(from.id, to.id))?.offered_rate;
            const reachable = reachability?.get(from.id)?.has(to.id);
            const label = view === 'traffic' ? rate === undefined ? 'No flow' : Number(rate.toPrecision(4)).toLocaleString()
              : reachable ? 'Yes' : 'No';
            const selected = source === from.id && target === to.id;
            return <td key={to.id}>{from.id === to.id ? '—' : <button type="button" disabled={locked}
              aria-label={`${from.name} to ${to.name}, ${label}`} aria-pressed={selected}
              style={view === 'traffic' && rate !== undefined && maxRate > 0
                ? { backgroundColor: `rgba(19, 119, 113, ${0.06 + 0.19 * Math.sqrt(rate / maxRate)})` } : undefined}
              onClick={() => chooseFlow(from.id, to.id)}>{label}</button>}</td>;
          })}</tr>)}</tbody>
        </table>
      </div>
    </>}
  </section>;
}
