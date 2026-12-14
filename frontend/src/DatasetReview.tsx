import { useEffect, useMemo, useState } from 'react';
import { Shuffle, Search, ArrowRight } from 'lucide-react';
import { api } from './api';
import type { GnnetDocument, Snapshot } from './studioTypes';
import './review.css';
import { organizedPositions, DeviceGlyph, type LayoutMode } from './NetworkLayout';

const root = '/api/dataset-explorer';
export type CatalogSelection = { id: string; document: GnnetDocument };
type Item = { id: string; node_count: number; active_flows: number; max_directed_offered_load_ratio: number; max_active_route_hops: number; provenance: { archive: string; row: number; graph: string } };
type Preview = { nodes: GnnetDocument['nodes']; links: GnnetDocument['links'] };
type Results = { total: number; items: Item[]; limit: number; offset: number };
const message = (e: unknown) => e instanceof Error ? e.message : String(e);
export function NetworkPicture({ document, selected, onSelect, route = [], load = false, thumbnail = false }: {
 document: GnnetDocument; selected?: string; onSelect?: (id: string) => void; route?: string[]; load?: boolean; thumbnail?: boolean;
}) {
 const [layout,setLayout]=useState<LayoutMode>('organized'),[dark,setDark]=useState(false);
 const points = useMemo(() => {
  const raw=layout==='organized'?organizedPositions(document):new Map(document.nodes.map(n=>[n.id,{x:n.x,y:n.y}]));
  const xs=[...raw.values()].map(n=>n.x),ys=[...raw.values()].map(n=>n.y);
  if(!xs.length)return new Map<string,{x:number;y:number}>();
  const left=Math.min(...xs),top=Math.min(...ys),w=Math.max(1,Math.max(...xs)-left),h=Math.max(1,Math.max(...ys)-top),scale=Math.min(680/w,350/h);
  return new Map([...raw].map(([id,n])=>[id,{x:40+(680-w*scale)/2+(n.x-left)*scale,y:35+(350-h*scale)/2+(n.y-top)*scale}]));
 },[document,layout]);
 const rates = useMemo(()=>{
  const result=new Map<string,number>();
  for(const f of document.flows)if(f.offered_rate>0)for(let i=1;i<f.route.length;i++){
   const key=JSON.stringify([f.route[i-1],f.route[i]]);result.set(key,(result.get(key)??0)+f.offered_rate);
  }
  return result;
 },[document]);
 const path=new Set(route.slice(1).map((b,i)=>JSON.stringify([route[i],b])));
 const glyphSize=document.nodes.length>100?14:document.nodes.length>35?23:32;
 return <div className={'rv-picture '+(dark?'rv-picture-dark':'')}>
 {!thumbnail&&<div className="rv-picture-tools"><label>Layout<select value={layout} onChange={e=>setLayout(e.target.value as LayoutMode)}><option value="organized">Organized</option><option value="original">Archived coordinates</option></select></label><button className="control" onClick={()=>setDark(v=>!v)}>{dark?'Light canvas':'Dark canvas'}</button></div>}
 <div className="rv-graph"><svg viewBox="0 0 760 450" role="img" aria-label="Actual configured network topology">
 {document.links.map(l=>{
  const a=points.get(l.source),b=points.get(l.target);if(!a||!b)return null;
  const f=JSON.stringify([l.source,l.target]),r=JSON.stringify([l.target,l.source]),active=path.has(f)||path.has(r);
  const ratio=Math.max(l.forward.bandwidth>0?(rates.get(f)??0)/l.forward.bandwidth:0,l.reverse&&l.reverse.bandwidth>0?(rates.get(r)??0)/l.reverse.bandwidth:0);
  const hot=load&&ratio>=1,color=active?'#C18425':hot?'#B64A35':dark?'#8CAD94':'#758D80';
  return <line key={l.id} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={color} strokeWidth={active?3.5:hot?2.8:1.3} opacity={route.length&&!active?.16:.9}><title>{l.source} {l.reverse?'↔':'→'} {l.target}{load?' · Peak directed offered load '+(ratio*100).toFixed(1)+'%':''}</title></line>;
 })}
 {document.nodes.map(n=>{const p=points.get(n.id);if(!p)return null;const label='R'+n.name;
 return <g key={n.id} transform={'translate('+p.x+' '+p.y+')'} opacity={route.length&&!route.includes(n.id)?.35:1} onClick={()=>onSelect?.(n.id)} style={{cursor:onSelect?'pointer':'default'}}>
 <title>{'Router '+n.name}</title>{selected===n.id&&<circle r={glyphSize*.68} fill="#F18C78" opacity=".5"/>}
 <g transform={'translate('+(-glyphSize/2)+' '+(-glyphSize*.4)+')'}><DeviceGlyph size={glyphSize}/></g>
 {(!thumbnail&&(document.nodes.length<=50||selected===n.id||route.includes(n.id)))&&<text x="0" y={glyphSize*.4+11} fill={dark?'#F5F3EB':'#183A34'} fontSize="10" fontWeight="600" textAnchor="middle" paintOrder="stroke" stroke={dark?'#102923':'#FCFBF6'} strokeWidth="3">{label}</text>}
 </g>})}
 </svg></div>
 {!thumbnail&&<p className="rv-picture-caption">{layout==='organized'?'Connectivity-based layout. Device positions are visual only.':'Original archived coordinates.'} {load?'Rust highlights links with at least 100% offered load.':'All original connections retained.'}</p>}
 </div>;
}

export default function DatasetReview({ onOpen, onProject }: {
 onOpen: (value: CatalogSelection, destination: 'Network Analyzer'|'Performance Prediction')=>void;
 onProject: (id:string)=>void;
}) {
 const [q,setQ]=useState(''),[size,setSize]=useState(''),[condition,setCondition]=useState(''),[offset,setOffset]=useState(0);
 const [minHops,setMinHops]=useState(''),[maxHops,setMaxHops]=useState(''),[minIntensity,setMinIntensity]=useState(''),[maxIntensity,setMaxIntensity]=useState(''),[topology,setTopology]=useState('');
 const [seed,setSeed]=useState<number>(),[result,setResult]=useState<Results>(),[chosen,setChosen]=useState<CatalogSelection>();
 const [previews,setPreviews]=useState<Record<string,Preview|null>>({});
 const [error,setError]=useState(''),[busy,setBusy]=useState(false),[saving,setSaving]=useState(false),[name,setName]=useState('');
 useEffect(()=>{
  const controller=new AbortController();setBusy(true);setError('');
  const p=new URLSearchParams({limit:'12',offset:String(offset)});
  for(const [key,value] of Object.entries({q,node_count:size,congestion:condition,min_hops:minHops,max_hops:maxHops,min_intensity:minIntensity,max_intensity:maxIntensity,topology}))if(value)p.set(key,value);
  if(seed!==undefined)p.set('seed',String(seed));
  const timer=window.setTimeout(()=>{api<Results>(root+'/scenarios?'+p,{signal:controller.signal}).then(setResult).catch(e=>{if(!controller.signal.aborted){setError(message(e));setResult(undefined)}}).finally(()=>{if(!controller.signal.aborted)setBusy(false)})},180);
  return ()=>{window.clearTimeout(timer);controller.abort()};
 },[q,size,condition,offset,seed,minHops,maxHops,minIntensity,maxIntensity,topology]);
 useEffect(()=>{
  if(!result)return;
  const controller=new AbortController();
  setPreviews({});
  async function loadPreviews(){
   const items=result!.items;
   for(let i=0;i<items.length;i+=3){
    if(controller.signal.aborted)return;
    await Promise.all(items.slice(i,i+3).map(async item=>{
     try{const preview=await api<Preview>(root+'/scenarios/'+encodeURIComponent(item.id)+'/preview',{signal:controller.signal});if(!controller.signal.aborted)setPreviews(p=>({...p,[item.id]:preview}))}
     catch{if(!controller.signal.aborted)setPreviews(p=>({...p,[item.id]:null}))}
    }));
   }
  }
  void loadPreviews();
  return()=>controller.abort();
 },[result]);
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
 return <div className="rv-page"><header className="rv-heading"><small>DISCOVER / GNNet 2021</small><h1>Find your network.</h1><p>Pick a real network from the collection. Start small, explore a busy network, or find one by size. No networking knowledge required.</p></header>
 <div className="rv-discover-tabs" aria-label="Browse by objective">{[{label:"All networks",size:"",condition:""},{label:"Start small",size:"25",condition:""},{label:"Explore busy links",size:"",condition:"high"},{label:"Investigate overload",size:"",condition:"overloaded"},{label:"Larger networks",size:"50",condition:""}].map(p=><button key={p.label} aria-pressed={size===p.size&&condition===p.condition} onClick={()=>{setSize(p.size);setCondition(p.condition);setOffset(0)}}>{p.label}</button>)}</div>
 <section className="rv-filter"><label><Search size={15}/> Search<input value={q} onChange={reset(setQ)} placeholder="Archive, graph, route or scenario ID"/></label><label>Routers<select value={size} onChange={reset(setSize)}><option value="">All sizes</option>{[25,30,35,40,45,50].map(n=><option key={n}>{n}</option>)}</select></label><label>Configured load<select value={condition} onChange={reset(setCondition)}><option value="">Any condition</option><option value="below_high">Below 80%</option><option value="high">80–99.9%</option><option value="overloaded">At least 100%</option></select></label><button className="control" onClick={()=>{setOffset(0);setSeed(Date.now()%2147483647)}}><Shuffle size={15}/> Shuffle results</button></section>
 <details className="rv-more"><summary>Advanced filters</summary><div className="rv-filter">{[[minHops,setMinHops,'Minimum hops'],[maxHops,setMaxHops,'Maximum hops'],[minIntensity,setMinIntensity,'Minimum intensity'],[maxIntensity,setMaxIntensity,'Maximum intensity']].map(([v,f,label])=><label key={String(label)}>{String(label)}<input type="number" min="0" step="any" value={String(v)} onChange={reset(f as (v:string)=>void)}/></label>)}<label>Topology SHA-256<input value={topology} onChange={reset(setTopology)}/></label></div></details>
 {error&&<p role="alert" className="inline-error">{error}</p>}
 <section className="rv-atlas"><div className="rv-list-title"><h2>{busy?'Loading networks…':(result?.total??0).toLocaleString()+' networks to explore'}</h2><span className="rv-muted">GNNet · Real configurations</span></div>
 <div className="rv-gallery">{result?.items.map(item=>{
  const p=previews[item.id];
  return <button className={'rv-network-tile '+(chosen?.id===item.id?'rv-selected':'')} key={item.id} disabled={saving||busy} onClick={()=>void inspect(item)}>
   {p?<NetworkPicture document={{nodes:p.nodes,links:p.links,flows:[]} as GnnetDocument} thumbnail/>:<div className="rv-thumbnail-pending">{p===null?'Preview unavailable':'Loading real topology…'}</div>}
   <span className="rv-tile-info"><strong>{item.node_count} routers</strong><span>{item.active_flows.toLocaleString()} active flows · {item.max_active_route_hops} max hops</span><span className={item.max_directed_offered_load_ratio>=1?'rv-load-hot':'rv-load-normal'}>{(item.max_directed_offered_load_ratio*100).toFixed(1)}% peak offered load</span><span className="rv-tile-foot">Inspect network <ArrowRight size={16}/></span></span>
  </button>
 })}</div>
 {!busy&&!result?.items.length&&!error&&<p>No matching scenarios in this local catalog. Try All networks.</p>}
 <div className="rv-pagination"><button className="control" disabled={!offset||busy} onClick={()=>setOffset(o=>Math.max(0,o-12))}>Previous</button><span>{result?.total?offset+1:0}–{Math.min(offset+12,result?.total??0)} of {result?.total??0}</span><button className="control" disabled={busy||!result||offset+12>=result.total} onClick={()=>setOffset(o=>o+12)}>Next</button></div></section>
 {chosen&&<div className="rv-detail-backdrop" onClick={()=>setChosen(undefined)}><section className="rv-panel rv-detail" role="dialog" aria-modal="true" aria-label="Network configuration" onClick={e=>e.stopPropagation()}><div className="rv-list-title"><h2>{chosen.document.nodes.length} routers · actual configuration</h2><button className="control" onClick={()=>setChosen(undefined)}>Close</button></div><NetworkPicture document={chosen.document} load/><p>{chosen.document.links.length} physical connections · {chosen.document.flows.filter(f=>f.offered_rate>0).length.toLocaleString()} active configured paths</p><p>Highlighted connections have configured offered load at or above capacity. This is not measured packet loss.</p><button className="action" onClick={()=>onOpen(chosen,'Network Analyzer')}>Open network</button><details><summary>Source details and save a copy</summary><p className="rv-muted">{chosen.document.provenance.archive}</p><label>Project name<input value={name} onChange={e=>setName(e.target.value)}/></label><button className="control" disabled={saving||!name.trim()} onClick={()=>void save()}>Save independent project</button></details></section></div>}
 </div>;
}
