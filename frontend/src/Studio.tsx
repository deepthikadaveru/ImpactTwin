import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from 'react';
import { FolderPlus, Network, Plus, Route as RouteIcon, Save } from 'lucide-react';
import { api } from './api';
import StudioCanvas from './StudioCanvas';
import StudioInspector, { TrafficEditor } from './StudioInspector';
import StudioLabPlan from './StudioLabPlan';
import NetworkLibrary from './NetworkLibrary';
import { projectUrl, type Connection, type Device, type Project, type Revision, type Route, type Selection,
  type GnnetDocument, type Snapshot, type StudioDocument, type StudioReview } from './studioTypes';
import './studio.css';

type History = { past: StudioDocument[]; current: StudioDocument; future: StudioDocument[] };
const GnnetWorkspace = lazy(() => import('./GnnetWorkspace'));
const templates = ['blank', 'line', 'ring', 'star', 'tree', 'hierarchical', 'mesh'];
const initial = (current: StudioDocument): History => ({ past: [], current, future: [] });
const failure = (err: unknown) => err instanceof Error ? err.message : 'The request could not be completed.';
function downloadJson(filename: string, value: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
  const link = window.document.createElement('a');
  link.href = url; link.download = filename; link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const nextPort = (links: Connection[], id: string) => {
  const taken = new Set(links.flatMap((edge) => edge.source === id ? [edge.source_port] : edge.target === id ? [edge.target_port] : []));
  let i = 1;
  while (taken.has('eth' + i)) i++;
  return 'eth' + i;
};

export default function Studio({ showLabPlanner, onGnnetSelected, planRequest, entry, onSnapshot, onExperiment }: {
  onExperiment?: (name:string, document:StudioDocument)=>void; onSnapshot?: (snapshot: Snapshot | null) => void; showLabPlanner: () => void; onGnnetSelected: (selected: boolean) => void; planRequest: number; entry?: { action: 'atlas' | 'import' | 'build' | 'project'; serial: number; id?: string };
}) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [saved, setSaved] = useState<Snapshot | null>(null);
  const [history, setHistory] = useState<History | null>(null);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [selection, setSelection] = useState<Selection>(null);
  const [versions, setVersions] = useState<Revision[]>([]);
  const [template, setTemplate] = useState('ring');
  const [size, setSize] = useState(5);
  const [newName, setNewName] = useState('');
  const [source, setSource] = useState('');
  const [destination, setDestination] = useState('');
  const [review, setReview] = useState<StudioReview | null>(null);
  const [showing, setShowing] = useState<'proposed' | 'baseline'>('proposed');
  const [focus, setFocus] = useState<string>();
  const [confirmName, setConfirmName] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [loadKey, setLoadKey] = useState(0);
  const fileInput = useRef<HTMLInputElement>(null);
  const createPanel = useRef<HTMLDetailsElement>(null);
  const document = history?.current;
  const dirty = saved?.document.format === 'impacttwin.network.v1' && (name !== saved.name || description !== saved.description
    || JSON.stringify(document) !== JSON.stringify(saved.document));
  const readOnly = !!(saved?.example || saved?.archived || busy);
  const isGnnet = saved?.document.format === 'impacttwin.gnnet.v1';
  useEffect(() => onGnnetSelected(isGnnet), [isGnnet, onGnnetSelected]);
  useEffect(() => onSnapshot?.(saved), [saved, onSnapshot]);
  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    setLoading(true); setError('');
    api<Project[]>('/api/studio/projects', options).then(setProjects)
    .catch((err) => { if (!controller.signal.aborted) setError(failure(err)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [loadKey]);

  function load(snapshot: Snapshot, revisions: Revision[]) {
    setSaved(snapshot); setVersions(revisions);
    setHistory(snapshot.document.format === 'impacttwin.network.v1' ? initial(snapshot.document) : null);
    setName(snapshot.name); setDescription(snapshot.description); setSelection(null);
    setConfirmName(''); setReview(null); setShowing('proposed'); setFocus(undefined);
    setSource(snapshot.document.nodes[0]?.id ?? '');
    setDestination(snapshot.document.nodes.at(-1)?.id ?? '');
    if (!snapshot.example && !snapshot.archived) {
      try {
        const stored = JSON.parse(localStorage.getItem('impacttwin.recent_networks.v1') ?? '[]');
        const recent = Array.isArray(stored) ? stored.filter((id) => typeof id === 'string' && id !== snapshot.id) : [];
        localStorage.setItem('impacttwin.recent_networks.v1', JSON.stringify([snapshot.id, ...recent].slice(0, 6)));
      } catch { /* The project is usable without browser storage. */ }
    }
  }
  const confirmDiscard = () => !dirty || window.confirm('Switch projects and discard unsaved design edits?');
  const run = async (operation: () => Promise<void>) => {
    setBusy(true); setError(''); setNotice('');
    try { await operation(); } catch (err) { setError(failure(err)); }
    finally { setBusy(false); }
  };
  const refreshProjects = async () => setProjects(await api<Project[]>('/api/studio/projects'));
  const open = async (id: string, revision?: number) => {
    const [snapshot, rows] = await Promise.all([
      api<Snapshot>(projectUrl(id) + (revision ? '?revision=' + revision : '')),
      api<Revision[]>(projectUrl(id) + '/versions'),
    ]);
    load(snapshot, rows);
  };
  const create = (event: FormEvent) => {
    event.preventDefault();
    if (!confirmDiscard()) return;
    void run(async () => {
      const snapshot = await api<Snapshot>('/api/studio/projects', { method: 'POST', body: JSON.stringify({
        name: newName, template, size,
      }) });
      await open(snapshot.id); await refreshProjects(); setNewName('');
      if (createPanel.current) createPanel.current.open = false;
      setNotice(snapshot.name + ' created and saved as version 1.');
    });
  };
  const save = () => {
    if (!saved || !document) return;
    void run(async () => {
      const result = await api<Snapshot>(projectUrl(saved.id), { method: 'PUT', body: JSON.stringify({
        revision: saved.revision, name, description, document,
      }) });
      const historyRows = await api<Revision[]>(projectUrl(saved.id) + '/versions');
      // The committed draft stays on screen with the user's route and inspector selection.
      setSaved(result); setVersions(historyRows);
      setHistory(result.document.format === 'impacttwin.network.v1' ? initial(result.document) : null);
      setReview(null); setShowing('proposed');
      await refreshProjects(); setNotice('Saved version ' + result.revision + '.');
    });
  };
  const duplicate = () => {
    if (!saved || !confirmDiscard()) return;
    void run(async () => {
      const clone = await api<Snapshot>(projectUrl(saved.id) + '/duplicate?revision=' + saved.loaded_revision, { method: 'POST' });
      await open(clone.id); await refreshProjects(); setNotice('Copied saved configuration into a new project.');
    });
  };
  const saveGnnet = (draft: GnnetDocument) => {
    if (!saved) return;
    void run(async () => {
      const result = await api<Snapshot>(projectUrl(saved.id), { method: 'PUT', body: JSON.stringify({
        revision: saved.revision, name: saved.name, description: saved.description, document: draft,
      }) });
      await open(result.id, result.loaded_revision); await refreshProjects();
      setNotice('Saved version ' + result.revision + '.');
    });
  };
  const archive = () => {
    if (!saved || confirmName !== saved.name || !confirmDiscard()) return;
    void run(async () => {
      await api<void>(projectUrl(saved.id) + '/archive', { method: 'POST', body: JSON.stringify({ name: confirmName, revision: saved.revision }) });
      setSaved(null); setHistory(null); await refreshProjects(); setNotice('Project archived. Its saved versions are preserved.');
    });
  };
  const change = (next: StudioDocument) => {
    if (readOnly) return;
    setHistory((value) => value && { past: [...value.past.slice(-49), value.current], current: next, future: [] });
    setReview(null); setNotice(''); setShowing('proposed');
  };
  const undo = () => {
    setHistory((value) => value && value.past.length ? {
      past: value.past.slice(0, -1), current: value.past.at(-1)!, future: [value.current, ...value.future],
    } : value);
    setReview(null); setShowing('proposed');
  };
  const redo = () => {
    setHistory((value) => value && value.future.length ? {
      past: [...value.past, value.current], current: value.future[0], future: value.future.slice(1),
    } : value);
    setReview(null); setShowing('proposed');
  };
  const addDevice = (kind: Device['kind']) => {
    if (!document || document.nodes.length >= 120) return;
    const id = 'n-' + crypto.randomUUID();
    const label = kind === 'router' ? 'Router ' : 'Endpoint ';
    let i = 1;
    while (document.nodes.some((node) => node.name.toLowerCase() === (label + i).toLowerCase())) i++;
    const device = { id, name: label + i, kind,
      x: (document.nodes.length % 6) * 145 - 200, y: Math.floor(document.nodes.length / 6) * 105 + 100 };
    change({ ...document, nodes: [...document.nodes, device] });
    setSelection({ kind: 'device', id }); setFocus(id);
    if (!source) setSource(id);
    if (source && (!destination || destination === source)) setDestination(id);
  };
  const connect = (a: string, b: string) => {
    if (!document || readOnly || document.links.length >= 400) return;
    if (a === b || !document.nodes.some((node) => node.id === a) || !document.nodes.some((node) => node.id === b)) {
      setError('Choose two different devices in the proposed topology.');
      return;
    }
    if (document.links.some((link) => (link.source === a && link.target === b) || (link.source === b && link.target === a))) {
      setError('These devices are already connected. Edit that link to change its directions.');
      return;
    }
    const id = 'l-' + crypto.randomUUID();
    const link = { id, source: a, target: b, source_port: nextPort(document.links, a), target_port: nextPort(document.links, b),
      cost: 10, reverse_cost: 10, capacity_mbps: null, reverse_capacity_mbps: null, source_ip: null, target_ip: null };
    change({ ...document, links: [...document.links, link] }); setSelection({ kind: 'link', id }); setError('');
  };
  const move = (points: { id: string; x: number; y: number }[]) => {
    if (!document || readOnly) return;
    const mapping = new Map(points.map((point) => [point.id, point]));
    const updated = document.nodes.map((node) => mapping.has(node.id) ? { ...node, ...mapping.get(node.id) } : node);
    if (updated.some((node, index) => node.x !== document.nodes[index].x || node.y !== document.nodes[index].y)) {
      change({ ...document, nodes: updated });
    }
  };
  const compare = () => {
    if (!saved || !document || !source || !destination || source === destination) return;
    void run(async () => {
      setReview(null);
      setReview(await api<StudioReview>(projectUrl(saved.id) + '/review', { method: 'POST', body: JSON.stringify({
        baseline_revision: saved.loaded_revision, proposed: document, source, target: destination,
      }) }));
      setShowing('proposed'); setNotice('Calculated route comparison is ready.');
    });
  };
  const importProject = (file?: File) => {
    if (!file || !confirmDiscard()) return;
    void run(async () => {
      const graphml = /\.(graphml|xml)$/i.test(file.name);
      if (file.size > (graphml ? 500_000 : 3_000_000)) throw new Error('This file exceeds the import size limit.');
      const raw = await file.text();
      const decoded = graphml ? null : JSON.parse(raw);
      const title = file.name.replace(/\.[^.]+$/, '').slice(0, 120) || 'Imported network';
      const snapshot = await api<Snapshot>('/api/studio/projects' + (graphml ? '/import-graphml' : ''), {
        method: 'POST', body: JSON.stringify(graphml ? { name: title, xml: raw } :
          { name: decoded.name ?? title, description: decoded.description ?? '', document: decoded.document ?? decoded }),
      });
      await open(snapshot.id); await refreshProjects(); setNotice('Imported as a new independent project.');
    });
  };

  const proposedIds = new Set(document?.nodes.map((node) => node.id));
  const options = [...(document?.nodes ?? []), ...(saved?.document.nodes.filter((node) => !proposedIds.has(node.id)) ?? [])];
  const routeFor = (side: 'baseline' | 'proposed') => review?.[side].flows.find((row) => row.source === source && row.destination === destination);
  const visibleDoc = showing === 'baseline' && saved ? saved.document : document;
  const openProject = (id: string) => { if (confirmDiscard()) void run(() => open(id)); };
  const handledEntry = useRef(0);
  useEffect(() => {
    if (!entry || entry.serial === handledEntry.current) return;
    handledEntry.current = entry.serial;
    if (!confirmDiscard()) return;
    if (entry.action === 'project' && entry.id) { void run(() => open(entry.id!)); return; }
    if (entry.action === 'import') { fileInput.current?.click(); return; }
    setSaved(null); setHistory(null); setError(''); setNotice('');
    if (entry.action === 'build' && createPanel.current) {
      createPanel.current.open = true; createPanel.current.querySelector('input')?.focus();
    }
  }, [entry]);
  const browse = () => { if (confirmDiscard()) { setSaved(null); setHistory(null); setError(''); setNotice(''); } };
  return <>
    <div className="planner-title"><div><h1>Network Studio</h1><p>Understand a network before changing it.</p></div>
      {saved && <button className="control" disabled={busy} onClick={browse}>Browse networks</button>}</div>
    {error && <div className="inline-error" role="alert"><p>{error}</p>{!saved && <button className="control" onClick={() => setLoadKey(loadKey + 1)}>Retry Studio</button>}</div>}
    {notice && <p className="studio-notice" role="status">{notice}</p>}
    {loading && <p role="status">Loading network projects…</p>}
    <div className="studio-layout">
      <aside className="workspace-card studio-projects" aria-label="Projects">
        <h2>Projects</h2>
        <div className="studio-project-list">
          {projects.filter((item) => !item.archived).map((item) => <button type="button" key={item.id} disabled={busy}
            aria-current={saved?.id === item.id ? 'true' : undefined}
            onClick={() => openProject(item.id)}>
            <Network size={15}/><span>{item.name}<small>{item.example ? 'Verified example' : 'Version ' + item.revision}</small></span>
          </button>)}
        </div>
        <details ref={createPanel} className="disclosure"><summary>New network</summary>
          <form className="studio-create" onSubmit={create}>
            <label>Project name<input required maxLength={120} value={newName} onChange={(e) => setNewName(e.target.value)}/></label>
            <label>Topology template<select value={template} onChange={(e) => setTemplate(e.target.value)}>
              {templates.map((t) => <option key={t} value={t}>{t[0].toUpperCase() + t.slice(1)}</option>)}
            </select></label>
            {template !== 'blank' && <label>Device count<input type="number" min={template === 'ring' ? 3 : 2}
              max={template === 'mesh' ? 28 : 120} value={size} onChange={(e) => setSize(Number(e.target.value))}/></label>}
            <button className="action" type="submit" disabled={busy}><FolderPlus size={16}/> Create network</button>
          </form>
        </details>
        <button type="button" className="control" onClick={() => fileInput.current?.click()} disabled={busy}>Import JSON or GraphML</button>
        <input ref={fileInput} type="file" hidden accept=".json,.graphml,.xml" aria-label="Network import file"
          onChange={(event) => { importProject(event.target.files?.[0]); event.target.value = ''; }}/>
        {!!projects.some((item) => item.archived) && <details className="disclosure"><summary>Archived projects</summary>
          {projects.filter((item) => item.archived).map((item) => <div key={item.id} className="option-group">
            <button className="control" disabled={busy} onClick={() => { if (confirmDiscard()) void run(() => open(item.id)); }}>{item.name}</button>
            <button className="control" disabled={busy} onClick={() => {
              if (!confirmDiscard()) return;
              void run(async () => { await api<void>(projectUrl(item.id) + '/restore', { method: 'POST' }); await open(item.id); await refreshProjects(); });
            }}>Restore {item.name}</button>
          </div>)}</details>}
      </aside>

      {!saved && <div className="studio-main-wide"><NetworkLibrary projects={projects} busy={busy} open={openProject}
        importNetwork={() => fileInput.current?.click()} startBuild={() => {
          if (createPanel.current) {
            createPanel.current.open = true;
            createPanel.current.querySelector('input')?.focus();
          }
        }}/></div>}

      {saved?.document.format === 'impacttwin.gnnet.v1' && <div className="studio-main-wide">
        <section className="workspace-card studio-project-header">
          <h2>{saved.name}</h2>
          <p>GNNet 2021 · Explicit routes · Version {saved.loaded_revision}</p>
          <div className="option-group">
            <button className="control" disabled={busy} onClick={duplicate}>Copy to my projects</button>
            <button className="control" onClick={() => downloadJson('impacttwin-gnnet.json',
              { name: saved.name, description: saved.description, document: saved.document })}>Export JSON</button>
          </div>
          {!saved.example && <details className="disclosure"><summary>Project history and archiving</summary>
            <label>Saved version<select value={saved.loaded_revision} disabled={busy} onChange={(e) =>
              void run(() => open(saved.id, Number(e.target.value)))}>
              {versions.map((item) => <option value={item.revision} key={item.revision}>Version {item.revision}</option>)}</select></label>
            {!saved.archived && <><label>Confirm project name<input value={confirmName}
              onChange={(e) => setConfirmName(e.target.value)}/></label>
              <button className="control" disabled={busy || confirmName !== saved.name} onClick={archive}>Archive project</button></>}
          </details>}
        </section>
        <Suspense fallback={<p role="status">Opening the GNNet workspace…</p>}><GnnetWorkspace key={saved.id + ':' + saved.loaded_revision} document={saved.document} project={saved.id} revision={saved.loaded_revision}
          planRequest={planRequest}
          save={!readOnly && saved.revision === saved.loaded_revision ? saveGnnet : undefined}
          exportReview={(value) => downloadJson('impacttwin-gnnet-review.json', value)}/></Suspense>
      </div>}

      {saved?.document.format === 'impacttwin.network.v1' && document && visibleDoc?.format === 'impacttwin.network.v1' && <>
        <div className="studio-work">
          <section className="workspace-card studio-project-header">
            <h2>{name || 'Untitled network'}</h2>
            <p>{saved.example ? 'Verified example. Duplicate to edit or open the lab planner.' :
              'Saved version ' + saved.loaded_revision + (dirty ? ' · Unsaved proposal' : '') + ' · Analysis workspace'}</p>
            <div className="option-group">
              {saved.example && <button className="action" onClick={showLabPlanner}>Open verified lab planner</button>}{onExperiment&&<button className="action" disabled={busy||document.nodes.length<2} onClick={()=>onExperiment(name,document)}>Open experiment with this configuration</button>}
              <button className="control" onClick={duplicate} disabled={busy}>Duplicate saved version</button>
              <button className="control" onClick={() => downloadJson('impacttwin-network.json', { name, description, document })}>Export JSON</button>
              {!readOnly && <button className="action" disabled={!dirty && saved.loaded_revision === saved.revision} onClick={save}><Save size={16}/> Save new version</button>}
            </div>
            <details className="disclosure"><summary>Project details and version history</summary>
              <fieldset disabled={readOnly}>
                <label>Network name<input value={name} maxLength={120} onChange={(e) => setName(e.target.value)}/></label>
                <label>Description<textarea value={description} maxLength={1000} onChange={(e) => setDescription(e.target.value)}/></label>
              </fieldset>
              <label>Saved version<select value={saved.loaded_revision} disabled={busy} onChange={(e) => {
                if (confirmDiscard()) void run(() => open(saved.id, Number(e.target.value)));
              }}>{versions.map((item) => <option key={item.revision} value={item.revision}>Version {item.revision}</option>)}</select></label>
              {!saved.example && !saved.archived && <details className="disclosure"><summary>Archiving</summary>
                <label>Confirm project name<input value={confirmName} onChange={(e) => setConfirmName(e.target.value)}/></label>
                <button className="control" disabled={busy || confirmName !== saved.name} onClick={archive}>Archive project</button>
                <p>Saved history remains recoverable.</p>
              </details>}
            </details>
          </section>
          {!saved.example && !saved.archived && <section className="workspace-card studio-tools" aria-label="Editing tools">
            <div className="option-group">
              <button className="control" disabled={busy} onClick={() => addDevice('router')}><Plus size={15}/> Add router</button>
              <button className="control" disabled={busy} onClick={() => addDevice('endpoint')}>Add traffic endpoint</button>
              <button className="control" disabled={busy || !history?.past.length} onClick={undo}>Undo</button>
              <button className="control" disabled={busy || !history?.future.length} onClick={redo}>Redo</button>
              <button className="control" disabled={busy || !dirty} onClick={() => {
                if (window.confirm('Reset the proposal to the loaded version?')) load(saved, versions);
              }}>Reset proposal</button>
              <button className="control" disabled={busy || !document.nodes.length} onClick={() => change({ ...document,
                nodes: document.nodes.map((node, i) => ({ ...node, x: (i % 6) * 160, y: Math.floor(i / 6) * 125 })) })}>Grid layout</button>
              <button className="control" disabled={busy || !document.links.length} onClick={() => void run(async () => {
                change(await api<StudioDocument>('/api/studio/projects/tools/address', { method: 'POST', body: JSON.stringify(document) }));
                setNotice('Assigned isolated /30 addresses to unaddressed links.');
              })}>Assign IPv4 addresses</button>
            </div>
            <p>Drag a device to move it. Connect its right handle to another device’s left handle, or use the route controls below.</p>
          </section>}
          <StudioCanvas key={'canvas:' + saved.id + ':' + saved.loaded_revision} document={visibleDoc} selection={selection}
            readonly={readOnly || showing === 'baseline'} connect={connect} select={setSelection} move={move}
            route={routeFor(showing)} loads={review?.[showing].links} focus={focus}/>
          <section className="workspace-card studio-route">
            <h2>Route and change review</h2>
            <p>Pick the same endpoints in both states. Compare with saved version {saved.loaded_revision}.</p>
            <div className="route-form-line">
              <label>Source router or endpoint<select value={source} onChange={(e) => { setSource(e.target.value); setReview(null); setShowing('proposed'); }}>
                <option value="">Select source</option>{options.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}</select></label>
              <label>Destination router or endpoint<select value={destination} onChange={(e) => { setDestination(e.target.value); setReview(null); setShowing('proposed'); }}>
                <option value="">Select destination</option>{options.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}</select></label>
              <button className="action" onClick={compare} disabled={busy || !source || !destination || source === destination || !options.some((n) => n.id === source) || !options.some((n) => n.id === destination)}><RouteIcon size={15}/> Compare route</button>
              <button className="control" disabled={readOnly || !proposedIds.has(source) || !proposedIds.has(destination) || source === destination || document.links.length >= 400} onClick={() => connect(source, destination)}>Connect selected devices</button>
            </div>
            {review && <>
              <div className="option-group"><button className="control" aria-pressed={showing === 'baseline'} onClick={() => setShowing('baseline')}>Saved topology</button>
                <button className="control" aria-pressed={showing === 'proposed'} onClick={() => setShowing('proposed')}>Proposed topology</button>
                <button className="control" onClick={() => downloadJson('impacttwin-route-review.json', {
                  format: 'impacttwin.route-review.v1', project: { id: saved.id, name }, inspected_route: { source, destination },
                  saved_configuration: saved.document, proposed_configuration: document, review,
                })}>Export route review</button></div>
              <div className="side-by-side"><RouteResult label="Saved" route={routeFor('baseline')} document={saved.document}/>
                <RouteResult label="Proposed" route={routeFor('proposed')} document={document}/></div>
              <p>Directional links changed: {review.affected_links.length} · Inspected routes or declared demands changed: {review.affected_flow_pairs.length}</p>
              <ReviewRisks review={review} source={source} target={destination} document={document}/>
              <div className="forecast-note"><strong>Performance prediction unavailable</strong><p>{review.prediction.reasons.join(' ')}</p></div>
            </>}
          </section>
          <TrafficEditor document={document} change={change} readonly={readOnly}/>
          {!saved.example && !saved.archived && <StudioLabPlan key={'lab:' + saved.id + ':' + saved.loaded_revision}
            id={saved.id} revision={saved.loaded_revision} dirty={dirty}/>}
        </div>
        <div className="studio-context">
          <div className="workspace-card studio-search"><label>Find device<select disabled={busy} value={focus ?? ''} onChange={(e) => {
            setFocus(e.target.value); setSelection({ kind: 'device', id: e.target.value });
          }}><option value="" disabled>Select device</option>{visibleDoc.nodes.map((node) =>
            <option key={node.id} value={node.id}>{node.name}</option>)}</select></label></div>
          <StudioInspector document={visibleDoc} selection={selection} readonly={readOnly || showing === 'baseline'}
            change={change} select={setSelection} chooseEndpoint={(id, origin) => {
              if (origin) setSource(id); else setDestination(id);
              setReview(null); setShowing('proposed');
            }}/>
        </div>
      </>}
    </div>
  </>;
}

function RouteResult({ label, route, document }: { label: string; route?: Route; document: StudioDocument }) {
  const name = (id: string) => document.nodes.find((node) => node.id === id)?.name ?? id;
  const next = route?.edges.filter(([source]) => source === route.source).map(([, target]) => name(target)) ?? [];
  const describeArc = ([a, b]: [string, string]) => {
    const edge = document.links.find((link) => (link.source === a && link.target === b) || (link.source === b && link.target === a));
    if (!edge) return name(a) + ' → ' + name(b);
    const forward = edge.source === a;
    return name(a) + ':' + (forward ? edge.source_port : edge.target_port) + ' → ' +
      name(b) + ':' + (forward ? edge.target_port : edge.source_port);
  };
  return <section className="route-panel studio-route-result">
    <h3>{label} route</h3>
    {route?.reachable ? <>
      <p>Reachable · OSPF cost {route.cost}</p><p>Next devices: {next.join(', ')}</p>
      <p>{route.ecmp ? 'Equal-cost paths. Traffic split and per-link share are unknown.' :
        route.bottleneck_capacity == null ? 'Bottleneck capacity unknown.' : 'Bottleneck ' + route.bottleneck_capacity / 1e6 + ' Mb/s.'}</p>
      <details><summary>Traversed interfaces</summary><ul>{route.edges.map((arc) => <li key={arc.join(':')}>{describeArc(arc)}</li>)}</ul></details>
    </> : <p>{route ? 'Unreachable in this topology.' : 'Route endpoints do not both exist in this state.'}</p>}
  </section>;
}

function ReviewRisks({ review, source, target, document }: {
  review: StudioReview; source: string; target: string; document: StudioDocument;
}) {
  const reachable = new Set(review.proposed.flows.filter((route) => route.reachable)
    .map((route) => route.source + ':' + route.destination));
  const lost = review.baseline.flows.filter((before) => before.reachable &&
    !reachable.has(before.source + ':' + before.destination) &&
    (before.configured_demand > 0 || (before.source === source && before.destination === target)));
  const loaded = review.proposed.links.filter((link) => (link.offered_load_ratio ?? 0) >= 1);
  const label = (id: string) => document.nodes.find((node) => node.id === id)?.name ?? id;
  if (!lost.length && !loaded.length) return null;
  return <div className="studio-risk">
    <strong>Calculated risks</strong>
    {lost.length > 0 && <p>{lost.length} previously reachable route{lost.length === 1 ? ' becomes' : 's become'} unreachable. Review the removed device, connection, or direction.</p>}
    {!!loaded.length && <details><summary>{loaded.length} directional {loaded.length === 1 ? 'link' : 'links'} at or above configured capacity</summary>
      <ul>{loaded.map((link) => <li key={link.source + ':' + link.destination}>
        {label(link.source)} → {label(link.destination)} · {Math.round(link.offered_load_ratio! * 100)}% offered
      </li>)}</ul><p>Compare a higher capacity or a lower demand. Offered load uses your configured traffic and capacity.</p></details>}
  </div>;
}
