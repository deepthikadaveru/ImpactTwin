import { useEffect, useState } from 'react';
import { FlaskConical, GitCompareArrows, Network, ScrollText, Home, BookOpen, BookMarked } from 'lucide-react';
import { api, apiUrl, exportUrl } from './api';
import ChangeWorkspace, { type Evidence, type Topology } from './ChangeWorkspace';
import Planner from './Planner';
import Studio from './Studio';
import CampaignProgress from './CampaignProgress';
import './planner.css';
import { Academy, Discovery, FieldGuide } from './ImmersiveExperience';
import './immersive.css';

type Page = 'Home' | 'Academy' | 'Glossary' | 'Network Studio' | 'Plan a change' | 'Lab evidence' | 'Research & audit';
const pages = [
  { name: 'Home', icon: Home },
  { name: 'Academy', icon: BookOpen },
  { name: 'Network Studio', icon: Network },
  { name: 'Plan a change', icon: GitCompareArrows },
  { name: 'Lab evidence', icon: FlaskConical },
  { name: 'Research & audit', icon: ScrollText },
  { name: 'Glossary', icon: BookMarked },
] as const;

export default function App() {
  const [page, setPage] = useState<Page>('Home');
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [evidenceError, setEvidenceError] = useState(false);
  const [topology, setTopology] = useState<Topology | null>(null);
  const [trial, setTrial] = useState<string>();
  const [gnnetSelected, setGnnetSelected] = useState(false);
  const [planRequest, setPlanRequest] = useState(0);
  const [entry, setEntry] = useState<{ action: 'atlas' | 'import' | 'build'; serial: number }>();
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    api<Evidence | null>('/api/lab/trials', { signal }).then(setEvidence)
      .catch(() => { if (!signal.aborted) setEvidenceError(true); });
    api<Topology>('/api/topology', { signal }).then(setTopology).catch(() => {});
    return () => controller.abort();
  }, []);
  const navigate = (destination: Page) => {
    setPage(destination);
    window.scrollTo(0, 0);
  };
  function enter(destination: 'learn' | 'atlas' | 'import' | 'build') {
    if (destination === 'learn') { navigate('Academy'); return; }
    setEntry(previous => ({ action: destination, serial: (previous?.serial ?? 0) + 1 }));
    navigate('Network Studio');
  }
  return <div className="administrator immersive-app">
    <header className="admin-header">
      <div className="admin-header-inner">
        <button className="admin-brand" onClick={() => navigate('Home')}><Network size={24}/> ImpactTwin</button>
        <nav aria-label="Main navigation">
          {pages.map(({ name, icon: Icon }) => <button key={name} aria-current={page === name ? 'page' : undefined}
            onClick={() => {
              setTrial(undefined);
              if (name === 'Plan a change' && gnnetSelected) {
                setPage('Network Studio'); setPlanRequest((request) => request + 1);
              } else navigate(name);
            }}><Icon size={15}/>{name}</button>)}
        </nav>
      </div>
    </header>
    <main className={"admin-main immersive-main" + (page === "Home" ? " it-home-main" : "")}>
      {page === "Home" && <Discovery open={enter}/>}
      <div hidden={page !== "Academy"}><Academy explore={() => enter("atlas")}/></div>
      {page === "Glossary" && <FieldGuide learn={() => navigate("Academy")}/>}
      <div hidden={page !== 'Network Studio'}>
        <Studio showLabPlanner={() => navigate('Plan a change')} onGnnetSelected={setGnnetSelected} planRequest={planRequest} entry={entry}/>
      </div>
      <div hidden={page !== 'Plan a change'}>
        <Planner evidence={evidence} evidenceError={evidenceError} showTrial={(key) => { setTrial(key); navigate('Lab evidence'); }}/>
      </div>
      {page === 'Lab evidence' && <>
        <div className="planner-title"><div><h1>Lab evidence</h1><p>See what changed, what was measured and whether the lab returned to its starting state.</p></div>
          <button className="control" onClick={() => navigate('Plan a change')}>Return to plan</button></div>
        <ChangeWorkspace topology={topology} initialTrial={trial}/>
      </>}
      {page === 'Research & audit' && <Research evidence={evidence}/>}
    </main>
  </div>;
}

function Research({ evidence }: { evidence: Evidence | null }) {
  const evaluation = evidence?.prediction?.simulator_development;
  const [progress, setProgress] = useState<{ candidate: string; status: string; unique_paths: number;
    unique_scenarios: number; recorded_at: string }[] | null>(null);
  const [progressError, setProgressError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<NonNullable<typeof progress>>('/api/research/progress', { signal: controller.signal }).then(setProgress)
      .catch(() => { if (!controller.signal.aborted) setProgressError(true); });
    return () => controller.abort();
  }, []);
  return <>
    <div className="planner-title"><div><h1>Research &amp; audit</h1><p>Inspect the recorded inputs, validation results and limits behind the workspace.</p></div></div>
    <CampaignProgress/>
    <section className="workspace-card">
      <h2>Performance-model evidence</h2>
      <p>These checks use GNNet simulator data. The isolated lab is outside the training domain.</p>
      {evaluation ? <details className="disclosure"><summary>Candidate architectures and validation statistics</summary>
        <div className="table-scroll"><table>
          <thead><tr><th>Target</th><th>Checkpoint architecture</th><th>Mean absolute error</th><th>90% nominal interval, archive coverage</th></tr></thead>
          <tbody>{Object.entries(evaluation).map(([target, item]) => <tr key={target}><th>{target.replaceAll('_', ' ')}</th>
            <td>{item.checkpoint.split(':')[0]}</td><td>{item.mae.toFixed(4)} simulator units</td>
            <td>{(100 * item.archive_coverage).toFixed(1)}%</td></tr>)}</tbody>
        </table></div><p>Archive coverage counts archives whose sampled paths all fell within the interval. Independent final test evaluation is pending.</p>
      </details> : <p>No simulator validation report is available on this instance.</p>}
    </section>
    <section className="workspace-card">
      <h2>Training coverage</h2>
      <p>Distinct training paths and scenarios in the latest locally saved campaign reports. Counts alone do not establish model readiness.</p>
      <details className="disclosure"><summary>Checkpoint progress</summary>
        {progressError ? <p>Local training progress could not be loaded.</p> : progress === null ? <p role="status">Loading training progress…</p> :
          progress.length ? <div className="table-scroll"><table>
            <thead><tr><th>Candidate</th><th>Distinct paths</th><th>Training scenarios</th><th>Saved state</th></tr></thead>
            <tbody>{progress.map((row) => <tr key={row.candidate}><th>{row.candidate}</th><td>{row.unique_paths.toLocaleString()}</td>
              <td>{row.unique_scenarios.toLocaleString()}</td><td>{row.status.replaceAll('_', ' ')} · {new Date(row.recorded_at).toLocaleString()}</td></tr>)}</tbody>
          </table></div> : <p>No local training reports are available on this instance.</p>}
      </details>
    </section>
    <section className="workspace-card">
      <h2>Recorded evidence and exports</h2>
      <p>Use these exports for audits. Local campaign exports are stored separately from verified lab trial recordings.</p>
      <div className="option-group"><a className="control" href={apiUrl('/api/lab/trials')} download="lab-evidence.json">Download lab evidence JSON</a>
        <a className="control" href={exportUrl()}>Download campaign CSV</a>
        <a className="control" href={apiUrl('/api/reports/summary')}>View campaign audit summary</a></div>
    </section>
  </>;
}
