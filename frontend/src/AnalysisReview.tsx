import { useMemo, useState } from 'react';
import { api } from './api';
import { NetworkPicture, type CatalogSelection } from './DatasetReview';
import StudioCanvas from './StudioCanvas';
import type { Route, Selection } from './studioTypes';

const root='/api/dataset-explorer';
const fmt=(n:number)=>Number(n.toPrecision(5)).toLocaleString();
const stay=()=>{};
export function AnalyzerReview({ value, predict, plan }: {value:CatalogSelection;predict:()=>void;plan:()=>void}){
 const d=value.document;
 const [view,setView]=useState('Topology'),[source,setSource]=useState(d.nodes[0]?.id??''),[target,setTarget]=useState(d.nodes[1]?.id??''),[selection,setSelection]=useState<Selection>(null),[focus,setFocus]=useState<string>();
 const [page,setPage]=useState(0);
 const loads=useMemo(()=>{
  const map=new Map<string,{source:string;destination:string;capacity:number;offered_rate:number;offered_load_ratio:number|null}>();
  for(const l of d.links){map.set(JSON.stringify([l.source,l.target]),{source:l.source,destination:l.target,capacity:l.forward.bandwidth,offered_rate:0,offered_load_ratio:null});if(l.reverse)map.set(JSON.stringify([l.target,l.source]),{source:l.target,destination:l.source,capacity:l.reverse.bandwidth,offered_rate:0,offered_load_ratio:null})}
  for(const f of d.flows)for(let i=1;i<f.route.length;i++){const row=map.get(JSON.stringify([f.route[i-1],f.route[i]]));if(row)row.offered_rate+=f.offered_rate;}
  return [...map.values()].map(l=>({...l,offered_load_ratio:l.capacity>0?l.offered_rate/l.capacity:null})).sort((a,b)=>(b.offered_load_ratio??-1)-(a.offered_load_ratio??-1));
 },[d]);
 const active=useMemo(()=>d.flows.filter(f=>f.offered_rate>0),[d]);
 const flow=d.flows.find(f=>f.route[0]===source&&f.route.at(-1)===target);
 const route:Route|undefined=flow&&view==='Route'?{source,destination:target,reachable:true,cost:null,ecmp:false,edges:flow.route.slice(1).map((b,i)=>[flow.route[i],b]),configured_demand:flow.offered_rate,bottleneck_capacity:null}:undefined;
 const node=selection?.kind==='device'?d.nodes.find(n=>n.id===selection.id):undefined;
 const link=selection?.kind==='link'?d.links.find(l=>l.id===selection.id):undefined;
 return <div className="rv-page"><header className="rv-heading"><small>ANALYZE / ARCHIVED EXPLICIT ROUTES</small><h1>Understand your network.</h1><p>Configuration-only analysis, in native GNNet units.</p></header>
 <div className="rv-stats">{[[d.nodes.length,'Routers'],[d.links.length,'Physical connections'],[active.length,'Active flows'],[loads[0]?.offered_load_ratio==null?'Unknown':fmt(loads[0].offered_load_ratio*100)+'%','Peak offered load']].map(([n,t])=><div key={t}><small>{t}</small><strong>{n}</strong></div>)}</div>
 <div className="rv-tabs">{['Topology','Route','Congestion','Traffic'].map(v=><button key={v} className="control" aria-pressed={view===v} onClick={()=>setView(v)}>{v}</button>)}</div>
 <div className="rv-analysis"><div>{view==='Congestion'?<NetworkPicture document={d} load selected={node?.id}/>:<StudioCanvas document={d} selection={selection} readonly connect={stay} move={stay} select={setSelection} route={route} loads={view==='Topology'?undefined:loads} focus={focus}/>}</div>
 <aside className="rv-panel"><h2>Inspect</h2><label>Find router<select value={node?.id??''} onChange={e=>{setSelection({kind:'device',id:e.target.value});setFocus(e.target.value)}}><option value="">Select router</option>{d.nodes.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label>
 {node&&<><h3>{node.name}</h3><p>{d.links.filter(l=>l.source===node.id||l.target===node.id).length} connected links</p></>}
 {link&&<><h3>{link.source} → {link.target}</h3><p>Forward capacity: {fmt(link.forward.bandwidth)}</p><p>Reverse capacity: {link.reverse?fmt(link.reverse.bandwidth):'Not configured'}</p></>}
 <label>Flow source<select value={source} onChange={e=>{setSource(e.target.value);setView('Route')}}>{d.nodes.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label><label>Flow destination<select value={target} onChange={e=>{setTarget(e.target.value);setView('Route')}}>{d.nodes.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label>
 {flow?<><p className="rv-route">{flow.route.join(' → ')}</p><p>Offered rate: {fmt(flow.offered_rate)} · {flow.route.length-1} hops</p></>:<p>No archived path for that pair.</p>}
 <button className="action" onClick={predict}>Predict performance</button><button className="control" onClick={plan}>Plan a capacity change</button></aside></div>
 {view==='Congestion'?<section className="rv-panel"><h2>Highest directed offered loads</h2><div className="table-scroll"><table><thead><tr><th>Direction</th><th>Capacity</th><th>Demand</th><th>Load</th></tr></thead><tbody>{loads.slice(0,20).map(l=><tr key={JSON.stringify([l.source,l.destination])}><td>{l.source} → {l.destination}</td><td>{fmt(l.capacity)}</td><td>{fmt(l.offered_rate)}</td><td>{l.offered_load_ratio==null?'Unknown':fmt(l.offered_load_ratio*100)+'%'}</td></tr>)}</tbody></table></div></section>:view==='Traffic'?<section className="rv-panel"><h2>Active configured flows</h2><div className="table-scroll"><table><thead><tr><th>Source → Destination</th><th>Demand</th><th>Hops</th></tr></thead><tbody>{active.slice(page*25,page*25+25).map((f,i)=><tr key={i}><td><button className="control" onClick={()=>{setSource(f.route[0]);setTarget(f.route.at(-1)!);setView('Route')}}>{f.route[0]} → {f.route.at(-1)}</button></td><td>{fmt(f.offered_rate)}</td><td>{f.route.length-1}</td></tr>)}</tbody></table></div><div className="option-group"><button className="control" disabled={!page} onClick={()=>setPage(p=>p-1)}>Previous</button><button className="control" disabled={(page+1)*25>=active.length} onClick={()=>setPage(p=>p+1)}>Next</button></div></section>:null}
 </div>
}

type Run={id:string;predictions:{estimated_flows:number;abstentions:unknown[];outputs:{architecture:string;checkpoint_sha256:string}[]};comparison:null|{actuals:unknown[];directed_port_actuals:unknown[];models:unknown[]}};
export function PredictionReview({value}:{value:CatalogSelection}){
 const [run,setRun]=useState<Run>(),[busy,setBusy]=useState(false),[error,setError]=useState(''),[elapsed,setElapsed]=useState<number>();
 async function request(reveal=false){setBusy(true);setError('');const start=performance.now();try{const r=await api<Run>(root+(reveal&&run?'/runs/'+encodeURIComponent(run.id)+'/reveal':'/scenarios/'+encodeURIComponent(value.id)+'/predictions'),{method:'POST'});setRun(r);if(!reveal)setElapsed(performance.now()-start)}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
 function download(){if(!run)return;const url=URL.createObjectURL(new Blob([JSON.stringify(run,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='impacttwin-'+run.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 return <div className="rv-page"><header className="rv-heading"><small>PERFORMANCE / BLIND CHALLENGE</small><h1>Predict. Reveal. Compare.</h1><p>Training-partition demonstration. Not independent validation.</p></header><div className="rv-columns"><NetworkPicture document={value.document}/><section className="rv-panel"><h2>Prediction workflow</h2><p>{value.document.nodes.length} routers · Four provisional CPU models</p><ol><li>Load configuration</li><li>Commit predictions {run?'✓':''}</li><li>Reveal permitted simulator outcomes {run?.comparison?'✓':''}</li></ol><button className="action" disabled={busy||!!run} onClick={()=>void request()}>{busy&&!run?'Running predictions…':'Generate and save predictions'}</button><button className="control" disabled={busy||!run||!!run.comparison} onClick={()=>void request(true)}>Reveal actual measurements</button>{error&&<p role="alert" className="inline-error">{error}</p>}{run&&<><p>Run ID: <code>{run.id}</code></p><p>{run.predictions.estimated_flows} estimated flows · {run.predictions.abstentions.length} abstentions</p><p>Prediction request: {elapsed?.toFixed(0)} ms (includes server and transport)</p><button className="control" onClick={download}>Download evidence JSON</button><button className="control" disabled={busy} onClick={()=>setRun(undefined)}>Start another run</button></>}</section></div>
 {run&&<section className="rv-panel"><h2>Checkpoint identities</h2>{run.predictions.outputs.map(o=><details key={o.architecture}><summary>{o.architecture}</summary><code>{o.checkpoint_sha256}</code><pre>{JSON.stringify(o,null,2)}</pre></details>)}{run.comparison&&<><h2>Revealed evidence</h2><p>{run.comparison.actuals.length} path outcomes · {run.comparison.directed_port_actuals.length} directed port observations</p>{run.comparison.models.map((m,i)=><details key={i}><summary>Model comparison {i+1}</summary><pre>{JSON.stringify(m,null,2)}</pre></details>)}<details><summary>Actual path measurements</summary><pre>{JSON.stringify(run.comparison.actuals,null,2)}</pre></details></>}</section>}</div>
}
