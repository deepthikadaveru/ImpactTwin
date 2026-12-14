import { useEffect, useMemo, useState } from 'react';
import { Database, Shuffle, Search, ArrowRight } from 'lucide-react';
import { api } from './api';
import type { GnnetDocument, Snapshot } from './studioTypes';
import './review.css';

const root = '/api/dataset-explorer';
export type CatalogSelection = { id: string; document: GnnetDocument };
type Item = { id: string; node_count: number; active_flows: number; provenance: { archive: string; row: number; graph: string } };
type Results = { total: number; items: Item[]; limit: number; offset: number };
const message = (e: unknown) => e instanceof Error ? e.message : String(e);
export function NetworkPicture({ document, selected, onSelect, route = [], load = false }: {
 document: GnnetDocument; selected?: string; onSelect?: (id: string) => void; route?: string[]; load?: boolean;
}) {
 const points = useMemo(() => {
  const xs = document.nodes.map(n => n.x), ys = document.nodes.map(n => n.y);
  const left = Math.min(...xs), top = Math.min(...ys), w = Math.max(1, Math.max(...xs)-left), h = Math.max(1, Math.max(...ys)-top);
  const scale = Math.min(700/w, 390/h);
  return new Map(document.nodes.map(n => [n.id, {x: 30+(700-w*scale)/2+(n.x-left)*scale,y:30+(390-h*scale)/2+(n.y-top)*scale}]));
 }, [document]);
 const rates = useMemo(() => {
  const result = new Map<string,number>();
  for(const f of document.flows) for(let i=1;i<f.route.length;i++){
    const key=JSON.stringify([f.route[i-1],f.route[i]]);
    result.set(key,(result.get(key)??0)+f.offered_rate);
  }
  return result;
 },[document]);
 const path = new Set(route.slice(1).map((b,i)=>JSON.stringify([route[i],b])));
 return <div className="rv-graph"><svg viewBox="0 0 760 450" role="img" aria-label="Actual configured network topology">
 {document.links.map(l=>{
  const a=points.get(l.source),b=points.get(l.target); if(!a||!b)return null;
  const f=JSON.stringify([l.source,l.target]), r=JSON.stringify([l.target,l.source]);
  const active=path.has(f)||path.has(r);
  const ratio=Math.max(l.forward.bandwidth>0?(rates.get(f)??0)/l.forward.bandwidth:0,l.reverse&&l.reverse.bandwidth>0?(rates.get(r)??0)/l.reverse.bandwidth:0);
  return <line key={l.id} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={active?'#EDBC76':load&&ratio>=1?'#F18C78':'#749783'} strokeWidth={active?4:load&&ratio>=1?3:1.4} opacity={route.length&&!active?.16:1}/>;
 })}
 {document.nodes.map(n=>{const p=points.get(n.id)!;return <g key={n.id} onClick={()=>onSelect?.(n.id)} style={{cursor:onSelect?'pointer':'default'}}><circle cx={p.x} cy={p.y} r={document.nodes.length>100?3:6} fill={selected===n.id?'#EDBC76':'#B6DCB7'} opacity={route.length&&!route.includes(n.id)?.35:1}/>{(document.nodes.length<=30||selected===n.id||route.includes(n.id))&&<text x={p.x+9} y={p.y-7} fill="#F5F3EB" fontSize="10">{n.name}</text>}</g>})}
 </svg></div>;
}

export default function DatasetReview({ onOpen, onProject }: {
 onOpen: (value: CatalogSelection, destination: 'Network Analyzer'|'Performance Prediction')=>void;
 onProject: (id:string)=>void;
}) {
 const [q,setQ]=useState(''),[size,setSize]=useState(''),[condition,setCondition]=useState(''),[offset,setOffset]=useState(0);
 const [minHops,setMinHops]=useState(''),[maxHops,setMaxHops]=useState(''),[minIntensity,setMinIntensity]=useState(''),[maxIntensity,setMaxIntensity]=useState(''),[topology,setTopology]=useState('');
 const [seed,setSeed]=useState<number>(),[result,setResult]=useState<Results>(),[chosen,setChosen]=useState<CatalogSelection>();
 const [error,setError]=useState(''),[busy,setBusy]=useState(false),[saving,setSaving]=useState(false),[name,setName]=useState('');
 useEffect(()=>{
  const controller=new AbortController();setBusy(true);setError('');
  const p=new URLSearchParams({limit:'12',offset:String(offset)});
  for(const [key,value] of Object.entries({q,node_count:size,congestion:condition,min_hops:minHops,max_hops:maxHops,min_intensity:minIntensity,max_intensity:maxIntensity,topology}))if(value)p.set(key,value);
  if(seed!==undefined)p.set('seed',String(seed));
  const timer=window.setTimeout(()=>{api<Results>(root+'/scenarios?'+p,{signal:controller.signal}).then(setResult).catch(e=>{if(!controller.signal.aborted){setError(message(e));setResult(undefined)}}).finally(()=>{if(!controller.signal.aborted)setBusy(false)})},180);
  return ()=>{window.clearTimeout(timer);controller.abort()};
 },[q,size,condition,offset,seed,minHops,maxHops,minIntensity,maxIntensity,topology]);
 async function inspect(item:Item){
  setError('');setChosen(undefined);setSaving(true);
  try{const row=await api<{document:GnnetDocument}>(root+'/scenarios/'+encodeURIComponent(item.id));setChosen({id:item.id,document:row.document});setName('GNNet '+item.node_count+' routers · row '+item.provenance.row)}
  catch(e){setError(message(e))}finally{setSaving(false)}
 }
 async function save(){
  if(!chosen||!name.trim())return;setSaving(true);setError('');
  try{const project=await api<Snapshot>(root+'/scenarios/'+encodeURIComponent(chosen.id)+'/projects',{method:'POST',body:JSON.stringify({name:name.trim(),description:'Saved from Dataset Explorer'})});onProject(project.id)}
  catch(e){setError(message(e))}finally{setSaving(false)}
 }
 const reset=(fn:(v:string)=>void)=>(e:React.ChangeEvent<HTMLInputElement|HTMLSelectElement>)=>{setOffset(0);fn(e.target.value)};
 return <div className="rv-page"><header className="rv-heading"><small>DISCOVER / GNNet 2021</small><h1>Find your network.</h1><p>Explore real permitted configurations. Simulator outcomes remain hidden until a prediction is committed.</p></header>
 <section className="rv-filter"><label><Search size={15}/> Search<input value={q} onChange={reset(setQ)} placeholder="Archive, graph, route or scenario ID"/></label><label>Routers<select value={size} onChange={reset(setSize)}><option value="">All sizes</option>{[25,30,35,40,45,50].map(n=><option key={n}>{n}</option>)}</select></label><label>Configured load<select value={condition} onChange={reset(setCondition)}><option value="">Any condition</option><option value="below_high">Below 80%</option><option value="high">80–99.9%</option><option value="overloaded">At least 100%</option></select></label><button className="control" onClick={()=>{setOffset(0);setSeed(Date.now()%2147483647)}}><Shuffle size={15}/> Shuffle results</button></section>
 <details className="rv-more"><summary>Advanced filters</summary><div className="rv-filter">{[[minHops,setMinHops,'Minimum hops'],[maxHops,setMaxHops,'Maximum hops'],[minIntensity,setMinIntensity,'Minimum intensity'],[maxIntensity,setMaxIntensity,'Maximum intensity']].map(([v,f,label])=><label key={String(label)}>{String(label)}<input type="number" min="0" step="any" value={String(v)} onChange={reset(f as (v:string)=>void)}/></label>)}<label>Topology SHA-256<input value={topology} onChange={reset(setTopology)}/></label></div></details>
 {error&&<p role="alert" className="inline-error">{error}</p>}
 <div className="rv-columns"><section><div className="rv-list-title"><h2>{busy?'Searching…':(result?.total??0).toLocaleString()+' matching scenarios'}</h2><Database size={18}/></div>
 {result?.items.map(item=><button className={'rv-scenario '+(chosen?.id===item.id?'rv-selected':'')} key={item.id} disabled={saving||busy} onClick={()=>void inspect(item)}><span><strong>{item.node_count} routers</strong><small>{item.active_flows.toLocaleString()} active flows · Row {item.provenance.row}</small><small>{item.provenance.graph}</small></span><ArrowRight size={16}/></button>)}
 {!busy&&!result?.items.length&&!error&&<p>No matching scenarios in this local catalog.</p>}
 <div className="option-group"><button className="control" disabled={!offset||busy} onClick={()=>setOffset(o=>Math.max(0,o-12))}>Previous</button><button className="control" disabled={busy||!result||offset+12>=result.total} onClick={()=>setOffset(o=>o+12)}>Next</button></div></section>
 <section className="rv-panel">{chosen?<><h2>{chosen.document.nodes.length} routers · actual configuration</h2><NetworkPicture document={chosen.document}/><p>{chosen.document.links.length} physical connections · {chosen.document.flows.filter(f=>f.offered_rate>0).length.toLocaleString()} active configured paths</p><p className="rv-muted">{chosen.document.provenance.archive}</p><div className="option-group"><button className="action" onClick={()=>onOpen(chosen,'Network Analyzer')}>Analyze network</button><button className="control" onClick={()=>onOpen(chosen,'Performance Prediction')}>Predict performance</button></div><label>Save independent project<input value={name} onChange={e=>setName(e.target.value)}/></label><button className="control" disabled={saving||!name.trim()} onClick={()=>void save()}>Save and open project</button></>:<div className="rv-empty"><Database size={35}/><h2>Select a scenario</h2><p>Inspect its real topology and choose your next workflow.</p></div>}</section></div></div>;
}
