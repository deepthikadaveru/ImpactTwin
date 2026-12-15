import { useEffect, useState } from 'react';
import { Network } from 'lucide-react';
import { api } from './api';
import ChangeWorkspace, { type Evidence, type Topology } from './ChangeWorkspace';
import Planner from './Planner';
import Studio from './Studio';
import NetworkEntry from './NetworkEntry';
import ResearchReview from './ResearchReview';
import './planner.css';
import { Discovery } from './ImmersiveExperience';
import AcademyReview from './AcademyReview';
import './immersive.css';
import DatasetReview, { type CatalogSelection } from './DatasetReview';
import { PredictionReview } from './AnalysisReview';
import { GuidedAnalyzer } from './GuidedStudio';
import WhatIfReview from './WhatIfReview';
import Playground, { type StarterSelection, type PracticeStage } from './Playground';
import type { Snapshot } from './studioTypes';
import './review.css';

type Page='Home'|'Academy'|'Dataset Explorer'|'Network Designer'|'Network Analyzer'|'Performance Prediction'|'What-If Analysis'|'Digital Twin'|'My Projects'|'Experiment History'|'About';
const steps: Page[]=['Dataset Explorer','Network Analyzer','Performance Prediction','What-If Analysis','Digital Twin'];
const stepNames=['Explore','Understand','Predict','Experiment','Verify'];
export default function App(){
 const [page,setPage]=useState<Page>('Home');
 const [entryMode,setEntryMode]=useState<'build'|'import'>();
 const [starter,setStarter]=useState<StarterSelection>(),[practiceSerial,setPracticeSerial]=useState(0);
 const practicePages:Record<PracticeStage,Page>={understand:'Network Analyzer',predict:'Performance Prediction',experiment:'What-If Analysis',verify:'Digital Twin'};
 const practiceStage:PracticeStage=page==='Performance Prediction'?'predict':page==='What-If Analysis'?'experiment':page==='Digital Twin'?'verify':'understand';
 const inPractice=!!starter&&steps.includes(page)&&page!=='Dataset Explorer';
 const studioPage=steps.includes(page)||page==='Network Designer';
 const [evidence,setEvidence]=useState<Evidence|null>(null),[evidenceError,setEvidenceError]=useState(false),[topology,setTopology]=useState<Topology|null>(null);
 const [trial,setTrial]=useState<string>(),[gnnetSelected,setGnnetSelected]=useState(false),[planRequest,setPlanRequest]=useState(0);
 const [entry,setEntry]=useState<{action:'atlas'|'import'|'build'|'project';serial:number;id?:string}>();
 const [catalog,setCatalog]=useState<CatalogSelection>(),[snapshot,setSnapshot]=useState<Snapshot|null>(null),[error,setError]=useState(''),[experimentArc,setExperimentArc]=useState<string>();
 const [runs,setRuns]=useState<unknown>(),[projects,setProjects]=useState<Snapshot[]>([]);
 useEffect(()=>{const c=new AbortController();api<Evidence|null>('/api/lab/trials',{signal:c.signal}).then(setEvidence).catch(()=>{if(!c.signal.aborted)setEvidenceError(true)});api<Topology>('/api/topology',{signal:c.signal}).then(setTopology).catch(()=>{});return()=>c.abort()},[]);
 useEffect(()=>{const c=new AbortController();if(page==='Experiment History')api<unknown>('/api/dataset-explorer/runs',{signal:c.signal}).then(setRuns).catch(e=>{if(!c.signal.aborted)setError(e.message)});if(page==='My Projects')api<Snapshot[]>('/api/studio/projects',{signal:c.signal}).then(setProjects).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[page]);
 function navigate(p:Page){setError('');setPage(p);window.scrollTo(0,0)}
 function openProject(id:string){setEntryMode(undefined);setStarter(undefined);setCatalog(undefined);setEntry(e=>({action:'project',id,serial:(e?.serial??0)+1}));navigate('Network Designer')}
 function enter(destination:'learn'|'atlas'|'import'|'build'){if(destination==='learn'){navigate('Academy');return}if(destination==='atlas'){navigate('Dataset Explorer');return}setStarter(undefined);setCatalog(undefined);setEntryMode(destination);setEntry(undefined);navigate('Network Designer')}
 function go(p:Page){if(p==='What-If Analysis'&&gnnetSelected&&!catalog&&!starter){setPlanRequest(r=>r+1);navigate('Network Designer')}else navigate(p)}
 return <div className={'administrator immersive-app rv-shell rv-horizontal'+(studioPage?' rv-studio-shell':'')+(inPractice?' rv-practice-shell':'')}>
 <header className="rv-masthead"><button className="rv-brand" onClick={()=>navigate('Home')}><Network size={24}/>ImpactTwin</button>
 <nav aria-label="Main navigation" className="rv-editions"><button aria-current={page==='Academy'?'page':undefined} onClick={()=>navigate('Academy')}>Learn</button><button aria-current={steps.includes(page)||page==='Network Designer'?'page':undefined} onClick={()=>navigate('Dataset Explorer')}>Studio</button><button aria-current={page==='About'?'page':undefined} onClick={()=>navigate('About')}>About</button></nav>
 <label className="rv-library"><span>Your work</span><select aria-label="Your work" value={['My Projects','Experiment History','Network Designer'].includes(page)?page:''} onChange={e=>{if(e.target.value)navigate(e.target.value as Page)}}><option value="">Library ▾</option><option>My Projects</option><option>Experiment History</option><option>Network Designer</option></select></label></header>
 <main className={'rv-content'+(page==='Academy'?' ac-page':'')+(studioPage?' rv-studio-content':'')}>
 {studioPage&&<aside className="rv-workflow-sidebar"><div className="rv-context"><span className="rv-context-label">WORKING NETWORK</span><strong>{starter?starter.name+(starter.custom?' · Custom network':' · Practice network'):catalog?'GNNet · '+catalog.document.nodes.length+' routers':snapshot?snapshot.name+' · Revision '+snapshot.loaded_revision:'Choose a network from the collection'}</strong>{(catalog||starter)&&<button className="rv-text-link" onClick={()=>{setStarter(undefined);setCatalog(undefined);navigate('Dataset Explorer')}}>Clear selection</button>}</div><nav className="rv-journey" aria-label="Network workflow">{steps.map((p,i)=><button key={p} aria-label={stepNames[i]+" · "+(starter&&p==="Digital Twin"?"Virtual packet twin":p)} aria-current={page===p?'step':undefined} onClick={()=>go(p)}><span className="rv-step-num">0{i+1}</span><span>{stepNames[i]}</span><small>{starter&&p==='Digital Twin'?'Virtual packet twin':p}</small></button>)}</nav></aside>}
 <div className={studioPage?'rv-stage-content':undefined}>
 {error&&<p role="alert" className="inline-error">{error}</p>}
 {page==='Home'&&<><section className="rv-heading"><small>NETWORK CHANGE IMPACT PREDICTION</small><h1>Know what happens before you make a change.</h1></section><Discovery open={enter}/></>}
 <div hidden={page!=='Academy'}><AcademyReview explore={()=>enter('atlas')}/></div>
 <div hidden={page!=='Dataset Explorer'}><DatasetReview onStarter={value=>{setStarter(value);setCatalog(undefined);setPracticeSerial(v=>v+1);navigate('Network Analyzer')}} onOpen={(value,destination)=>{setStarter(undefined);setCatalog(value);setExperimentArc(undefined);navigate(destination)}} onProject={id=>{setCatalog(undefined);openProject(id)}}/></div>
 {page==='Network Designer'&&entryMode&&<NetworkEntry key={entryMode} mode={entryMode} onCancel={()=>{setEntryMode(undefined);navigate('Dataset Explorer')}} onOpen={value=>{if(value.document.format==='impacttwin.network.v1'&&value.document.nodes.length>=2){setSnapshot(value);setCatalog(undefined);setStarter({name:value.name,document:value.document,custom:true,lesson:'Imported or created network. Compare cumulative changes against the locked original.'});setPracticeSerial(v=>v+1);setEntryMode(undefined);navigate('What-If Analysis')}else{openProject(value.id)}}}/>}
 <div hidden={page!=='Network Designer'||!!entryMode}><Studio showLabPlanner={()=>navigate('What-If Analysis')} onGnnetSelected={setGnnetSelected} planRequest={planRequest} entry={entry} onSnapshot={setSnapshot} onExperiment={(name,document)=>{setCatalog(undefined);setStarter({name,document,custom:true,lesson:'Your imported or created network. Compare changes against this configuration.'});setPracticeSerial(v=>v+1);navigate('What-If Analysis')}}/></div>
 {starter&&<div hidden={!inPractice}><Playground key={practiceSerial} starter={starter} stage={practiceStage} onStage={stage=>navigate(practicePages[stage])} onBack={()=>navigate('Dataset Explorer')} onProject={openProject}/></div>}
 <div hidden={page!=='Network Analyzer'||inPractice}>{catalog?<GuidedAnalyzer key={catalog.id} document={catalog.document} predict={()=>navigate('Performance Prediction')} plan={arc=>{setExperimentArc(arc);navigate('What-If Analysis')}}/>:<section className="rv-panel"><h1>Choose a network to analyze</h1><p>Open an actual dataset configuration or use the existing project designer for custom-network route review.</p><button className="action" onClick={()=>navigate('Dataset Explorer')}>Browse dataset</button><button className="control" onClick={()=>navigate('Network Designer')}>Open project designer</button></section>}</div>
 <div hidden={page!=='Performance Prediction'||inPractice}>{catalog?<PredictionReview key={catalog.id} value={catalog}/>:<section className="rv-panel"><h1>Choose a permitted dataset scenario</h1><p>Blind forecasts use verified local checkpoints. Custom and lab networks are not automatically supported.</p><button className="action" onClick={()=>navigate('Dataset Explorer')}>Choose scenario</button></section>}</div>
 <div hidden={(page!=='What-If Analysis'&&!(catalog&&page==='Digital Twin'))||inPractice}>{catalog?<WhatIfReview key={catalog.id} value={catalog} initialArc={experimentArc} onBaseline={value=>{setCatalog(value);setExperimentArc(undefined)}} verify={page==='Digital Twin'}/>:<><div className="option-group"><button className="control" onClick={()=>navigate('Dataset Explorer')}>Choose GNNet baseline</button><button className="control" onClick={()=>navigate('Network Designer')}>Custom project review</button></div><Planner evidence={evidence} evidenceError={evidenceError} showTrial={key=>{setTrial(key);navigate('Digital Twin')}}/></>}</div>
 {page==='Digital Twin'&&!inPractice&&!catalog&&<><div className="planner-title"><div><h1>Digital Twin</h1><p>Recorded lab measurements, restoration and evidence.</p></div><button className="control" onClick={()=>navigate('What-If Analysis')}>Return to plan</button></div><ChangeWorkspace topology={topology} initialTrial={trial}/></>}
 {page==='My Projects'&&<section className="rv-panel"><h1>My Projects</h1>{projects.filter(p=>!p.archived).map(p=><button className="rv-scenario" key={p.id} onClick={()=>openProject(p.id)}><span>{p.name}<small>Revision {p.revision}</small></span></button>)}<button className="action" onClick={()=>enter('build')}>Create network</button></section>}
 {page==='Experiment History'&&<section className="rv-panel"><h1>Experiment History</h1><p>Persisted Dataset Explorer runs. Full record display for review; structured history navigation is pending.</p><pre>{runs===undefined?'Loading records…':JSON.stringify(runs,null,2)}</pre></section>}
 {page==='About'&&<ResearchReview/>}
 </div></main></div>
}
