import { useEffect, useState } from 'react';
import { GitCompareArrows, Network, ScrollText, Home, BookOpen, BookMarked, Database, Search, Brain, Activity, FolderOpen, History, PanelLeftClose } from 'lucide-react';
import { api, apiUrl, exportUrl } from './api';
import ChangeWorkspace, { type Evidence, type Topology } from './ChangeWorkspace';
import Planner from './Planner';
import Studio from './Studio';
import CampaignProgress from './CampaignProgress';
import './planner.css';
import { Academy, Discovery, FieldGuide } from './ImmersiveExperience';
import './immersive.css';
import DatasetReview, { type CatalogSelection } from './DatasetReview';
import { AnalyzerReview, PredictionReview } from './AnalysisReview';
import type { Snapshot } from './studioTypes';
import './review.css';

const groups = [
 {label:'GET STARTED',items:[{name:'Home',icon:Home},{name:'Academy',icon:BookOpen},{name:'Dataset Explorer',icon:Database}]},
 {label:'NETWORK INTELLIGENCE',items:[{name:'Network Designer',icon:Network},{name:'Network Analyzer',icon:Search},{name:'Performance Prediction',icon:Brain},{name:'What-If Analysis',icon:GitCompareArrows},{name:'Digital Twin',icon:Activity}]},
 {label:'YOUR WORK',items:[{name:'My Projects',icon:FolderOpen},{name:'Experiment History',icon:History},{name:'Research & audit',icon:ScrollText},{name:'Glossary',icon:BookMarked}]}
] as const;
type Page=typeof groups[number]['items'][number]['name'];
export default function App(){
 const [page,setPage]=useState<Page>('Home'),[collapsed,setCollapsed]=useState(false);
 const [evidence,setEvidence]=useState<Evidence|null>(null),[evidenceError,setEvidenceError]=useState(false),[topology,setTopology]=useState<Topology|null>(null);
 const [trial,setTrial]=useState<string>(),[gnnetSelected,setGnnetSelected]=useState(false),[planRequest,setPlanRequest]=useState(0);
 const [entry,setEntry]=useState<{action:'atlas'|'import'|'build'|'project';serial:number;id?:string}>();
 const [catalog,setCatalog]=useState<CatalogSelection>(),[snapshot,setSnapshot]=useState<Snapshot|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const [runs,setRuns]=useState<unknown>(),[projects,setProjects]=useState<Snapshot[]>([]);
 useEffect(()=>{const c=new AbortController();api<Evidence|null>('/api/lab/trials',{signal:c.signal}).then(setEvidence).catch(()=>{if(!c.signal.aborted)setEvidenceError(true)});api<Topology>('/api/topology',{signal:c.signal}).then(setTopology).catch(()=>{});return()=>c.abort()},[]);
 useEffect(()=>{const c=new AbortController();if(page==='Experiment History')api<unknown>('/api/dataset-explorer/runs',{signal:c.signal}).then(setRuns).catch(e=>{if(!c.signal.aborted)setError(e.message)});if(page==='My Projects')api<Snapshot[]>('/api/studio/projects',{signal:c.signal}).then(setProjects).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[page]);
 function navigate(p:Page){setError('');setPage(p);window.scrollTo(0,0)}
 function openProject(id:string){setEntry(e=>({action:'project',id,serial:(e?.serial??0)+1}));navigate('Network Designer')}
 function enter(destination:'learn'|'atlas'|'import'|'build'){if(destination==='learn'){navigate('Academy');return}if(destination==='atlas'){navigate('Dataset Explorer');return}setEntry(e=>({action:destination,serial:(e?.serial??0)+1}));navigate('Network Designer')}
 async function planCatalog(){if(!catalog)return;setBusy(true);setError('');try{const p=await api<Snapshot>('/api/dataset-explorer/scenarios/'+encodeURIComponent(catalog.id)+'/projects',{method:'POST',body:JSON.stringify({name:'What-if · GNNet '+catalog.document.nodes.length+' routers',description:'Independent baseline for capacity analysis'})});setEntry(e=>({action:'project',id:p.id,serial:(e?.serial??0)+1}));setPlanRequest(r=>r+1);navigate('Network Designer')}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
 function go(p:Page){if(p==='What-If Analysis'&&gnnetSelected&&!catalog){setPlanRequest(r=>r+1);navigate('Network Designer')}else navigate(p)}
 return <div className={'administrator immersive-app rv-shell'+(collapsed?' rv-collapsed':'')}><nav className="rv-nav" aria-label="Main navigation">
 <button className="rv-brand" onClick={()=>navigate('Home')}><Network size={24}/><span>ImpactTwin</span></button>
 <button className="rv-link" aria-label="Toggle navigation" aria-expanded={!collapsed} onClick={()=>setCollapsed(!collapsed)}><PanelLeftClose size={18}/><span>Collapse sidebar</span></button>
 {groups.map(g=><div key={g.label}><small>{g.label}</small>{g.items.map(({name,icon:Icon})=><button className="rv-link" style={{width:'100%'}} key={name} aria-label={name} title={name} aria-current={page===name?'page':undefined} onClick={()=>go(name)}><Icon size={17}/><span>{name}</span></button>)}</div>)}
 </nav><main className="rv-content"><div className="rv-context"><span>{catalog?'Dataset · '+catalog.document.nodes.length+' routers':snapshot?snapshot.name+' · Revision '+snapshot.loaded_revision:'No network selected'}</span><button className="control" onClick={()=>navigate('Dataset Explorer')}>Choose network</button>{catalog&&<button className="control" onClick={()=>setCatalog(undefined)}>Clear dataset selection</button>}</div>
 {error&&<p role="alert" className="inline-error">{error}</p>}
 {page==='Home'&&<><section className="rv-heading"><small>NETWORK CHANGE IMPACT PREDICTION</small><h1>Know what happens before you make a change.</h1><div className="option-group"><button className="action" onClick={()=>navigate('What-If Analysis')}>Start a What-If analysis</button><button className="control" onClick={()=>navigate('Dataset Explorer')}>Explore real networks</button></div></section><Discovery open={enter}/></>}
 <div hidden={page!=='Academy'}><Academy explore={()=>enter('atlas')}/></div>
 {page==='Glossary'&&<FieldGuide learn={()=>navigate('Academy')}/>}
 <div hidden={page!=='Dataset Explorer'}><DatasetReview onOpen={(value,destination)=>{setCatalog(value);navigate(destination)}} onProject={openProject}/></div>
 <div hidden={page!=='Network Designer'}><Studio showLabPlanner={()=>navigate('What-If Analysis')} onGnnetSelected={setGnnetSelected} planRequest={planRequest} entry={entry} onSnapshot={setSnapshot}/></div>
 <div hidden={page!=='Network Analyzer'}>{catalog?<AnalyzerReview key={catalog.id} value={catalog} predict={()=>navigate('Performance Prediction')} plan={()=>navigate('What-If Analysis')}/>:<section className="rv-panel"><h1>Choose a network to analyze</h1><p>Open an actual dataset configuration or use the existing project designer for custom-network route review.</p><button className="action" onClick={()=>navigate('Dataset Explorer')}>Browse dataset</button><button className="control" onClick={()=>navigate('Network Designer')}>Open project designer</button></section>}</div>
 <div hidden={page!=='Performance Prediction'}>{catalog?<PredictionReview key={catalog.id} value={catalog}/>:<section className="rv-panel"><h1>Choose a permitted dataset scenario</h1><p>Blind forecasts use verified local checkpoints. Custom and lab networks are not automatically supported.</p><button className="action" onClick={()=>navigate('Dataset Explorer')}>Choose scenario</button></section>}</div>
 <div hidden={page!=='What-If Analysis'}><section className="rv-heading"><small>WHAT-IF / IMMUTABLE BASELINE</small><h1>Experiment before you implement.</h1><p>Choose a baseline, calculate its changes and compare supported evidence.</p></section>{catalog?<section className="rv-panel"><h2>GNNet directed capacity intervention</h2><p>Save this configuration as an independent project to use the existing capacity comparison, provisional estimates and persistent alternatives. Other interventions are not yet supported for this dataset workflow.</p><button className="action" disabled={busy} onClick={()=>void planCatalog()}>{busy?'Saving baseline…':'Open capacity analysis'}</button></section>:<><div className="option-group"><button className="control" onClick={()=>navigate('Dataset Explorer')}>Choose GNNet baseline</button><button className="control" onClick={()=>navigate('Network Designer')}>Custom project review</button></div><Planner evidence={evidence} evidenceError={evidenceError} showTrial={key=>{setTrial(key);navigate('Digital Twin')}}/></>}</div>
 {page==='Digital Twin'&&<><div className="planner-title"><div><h1>Digital Twin</h1><p>Recorded lab measurements, restoration and evidence.</p></div><button className="control" onClick={()=>navigate('What-If Analysis')}>Return to plan</button></div><ChangeWorkspace topology={topology} initialTrial={trial}/></>}
 {page==='My Projects'&&<section className="rv-panel"><h1>My Projects</h1>{projects.filter(p=>!p.archived).map(p=><button className="rv-scenario" key={p.id} onClick={()=>openProject(p.id)}><span>{p.name}<small>Revision {p.revision}</small></span></button>)}<button className="action" onClick={()=>enter('build')}>Create network</button></section>}
 {page==='Experiment History'&&<section className="rv-panel"><h1>Experiment History</h1><p>Persisted Dataset Explorer runs. Full record display for review; structured history navigation is pending.</p><pre>{runs===undefined?'Loading records…':JSON.stringify(runs,null,2)}</pre></section>}
 {page==='Research & audit'&&<Research evidence={evidence}/>}
 </main></div>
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
