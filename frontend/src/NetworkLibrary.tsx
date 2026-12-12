import { useEffect, useId, useState } from 'react';
import { ArrowRight, FolderOpen, Network, Plus } from 'lucide-react';
import { api } from './api';
import type { Project } from './studioTypes';

type Preview = { nodes: { id: string; x: number; y: number }[]; links: [string, string][] };
type Example = Project & { available: boolean; nodes?: number; connections?: number; active_flows?: number;
  peak_load?: number; workload?: number; preview?: Preview };

function TopologyPreview({ preview }: { preview: Preview }) {
  const id = useId();
  const nodes = new Map(preview.nodes.map((node) => [node.id, node]));
  const xs = preview.nodes.map((node) => node.x), ys = preview.nodes.map((node) => node.y);
  const x = Math.min(...xs), y = Math.min(...ys);
  return <svg className="library-preview" role="img" aria-labelledby={id}
    viewBox={`${x - 55} ${y - 55} ${Math.max(...xs) - x + 110} ${Math.max(...ys) - y + 110}`}>
    <title id={id}>Topology from the GNNet configuration</title>
    {preview.links.map(([a, b]) => <line key={a + ':' + b} x1={nodes.get(a)?.x} y1={nodes.get(a)?.y}
      x2={nodes.get(b)?.x} y2={nodes.get(b)?.y}/>)}
    {preview.nodes.map((node) => <circle key={node.id} cx={node.x} cy={node.y} r="15"/>)}
  </svg>;
}

export default function NetworkLibrary({ busy, open, startBuild, importNetwork, projects }: {
  busy: boolean; open: (id: string) => void; startBuild: () => void; importNetwork: () => void; projects: Project[];
}) {
  const [examples, setExamples] = useState<Example[]>();
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');
  useEffect(() => {
    const request = new AbortController();
    api<Example[]>('/api/studio/projects/examples', { signal: request.signal })
      .then(setExamples).catch(() => { if (!request.signal.aborted) setError('The GNNet library could not be loaded.'); });
    return () => request.abort();
  }, []);
  let recentIds: string[] = [];
  try { recentIds = JSON.parse(localStorage.getItem('impacttwin.recent_networks.v1') ?? '[]'); } catch { /* storage is optional */ }
  const availableProjects = new Map(projects.filter((p) => !p.example && !p.archived).map((p) => [p.id, p]));
  const recent = (Array.isArray(recentIds) ? recentIds : []).flatMap((id) => availableProjects.get(id) ?? []);
  return <div className="network-library">
    <div className="library-intro">
      <div><h2>Choose a network to explore</h2><p>Trace how traffic moves, spot a busy link, and see how a change would affect it.</p></div>
      <div className="option-group">
        <button className="control" disabled={busy} onClick={importNetwork}><FolderOpen size={16}/> Import network</button>
        <button className="control" disabled={busy} onClick={startBuild}><Plus size={16}/> Build network</button>
      </div>
    </div>
    <section aria-label="GNNet examples">
      <div className="library-section">
        <div><h3>GNNet examples</h3><p>Actual simulator configurations with their original routes and traffic.</p></div>
        <label>Network size<select value={filter} onChange={(event) => setFilter(event.target.value)}>
          <option value="all">All sizes</option><option value="25">25 routers</option>
          <option value="35">35 routers</option><option value="50">50 routers</option>
        </select></label>
      </div>
      {error && <p role="alert">{error}</p>}
      {!examples && !error && <p role="status">Loading GNNet examples…</p>}
      <div className="library-grid">
        {examples?.filter((item) => filter === 'all' || Number(filter) === item.nodes).map((item) =>
          <article key={item.id} className="library-card">
            {item.preview && <TopologyPreview preview={item.preview}/>}
            <div className="library-card-body">
              <div><h4>{item.name}</h4>
                {item.available ? <>
                  <p>{item.nodes} routers · {item.connections} connections · {item.active_flows?.toLocaleString()} flows</p>
                  <p>Peak offered load <strong>{Math.round((item.peak_load ?? 0) * 100)}%</strong></p>
                </> : <p>Local archive unavailable.</p>}
              </div>
              <button className="control" disabled={busy || !item.available} onClick={() => open(item.id)}
                aria-label={'Open ' + item.name}>Open network <ArrowRight size={15}/></button>
            </div>
          </article>)}
      </div>
    </section>
    {recent.length > 0 && <section aria-label="Recently opened projects"><h3>Recently opened</h3>
      <div className="option-group">{recent.map((item) => <button className="control" key={item.id} disabled={busy}
        onClick={() => open(item.id)}><Network size={15}/>{item.name}</button>)}</div>
    </section>}
    <section className="library-lab"><div><h3>Five-router FRR lab</h3><p>Explore OSPF and recorded interventions on the educational lab.</p></div>
      <button className="control" disabled={busy} onClick={() => open('verified-frr')}>Open lab example <ArrowRight size={15}/></button></section>
  </div>;
}
