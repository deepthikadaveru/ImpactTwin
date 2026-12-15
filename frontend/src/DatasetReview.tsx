import { useEffect, useMemo, useState } from 'react';
import { Shuffle, Search, ArrowRight } from 'lucide-react';
import { api } from './api';
import type { GnnetDocument, Snapshot } from './studioTypes';
import './review.css';
import './studio-review.css';
import StarterNetworks from './StarterNetworks';
import type { StarterSelection } from './Playground';
import { organizedPositions, DeviceGlyph, type LayoutMode } from './NetworkLayout';

const root = '/api/dataset-explorer';
export type BaselineOption = { id:string; row:number; load:number; intensity:number; active:number; hops:number };
export type CatalogSelection = { id: string; document: GnnetDocument; topologyLabel?:string; baselines?:BaselineOption[] };
export function representativeBaseline<T extends {max_directed_offered_load_ratio:number;id:string}>(rows:T[]):T{const sorted=[...rows].sort((a,b)=>a.max_directed_offered_load_ratio-b.max_directed_offered_load_ratio||a.id.localeCompare(b.id));return sorted[Math.floor((sorted.length-1)/2)]}

type Item = { id: string; topology_id:string; routing_id:string; workload_intensity:number; node_count: number; active_flows: number; max_directed_offered_load_ratio: number; max_active_route_hops: number; provenance: { archive: string; row: number; graph: string } };
type Preview = { nodes: GnnetDocument['nodes']; links: GnnetDocument['links'] };
type Results = { total: number; items: Item[]; limit: number; offset: number };
const message = (e: unknown) => e instanceof Error ? e.message : String(e);
export function NetworkPicture({ document, selected, onSelect, route = [], load = false, thumbnail = false }: {
 document: Pick<GnnetDocument, 'nodes' | 'links' | 'flows'>; selected?: string; onSelect?: (id: string) => void; route?: string[]; load?: boolean; thumbnail?: boolean;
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

export default function DatasetReview({onOpen,onProject,onStarter}:{onStarter:(starter:StarterSelection)=>void;onOpen:(value:CatalogSelection,destination:'Network Analyzer'|'Performance Prediction'|'What-If Analysis')=>void;onProject:(id:string)=>void}){
 const [collection,setCollection]=useState<'starter'|'research'>('starter');
 const [items,setItems]=useState<Item[]>([]),[total,setTotal]=useState(0),[busy,setBusy]=useState(true),[error,setError]=useState(''),[reload,setReload]=useState(0);
 const [size,setSize]=useState(''),[condition,setCondition]=useState(''),[q,setQ]=useState(''),[group,setGroup]=useState(''),[page,setPage]=useState(0),[sort,setSort]=useState('load');
 const [previews,setPreviews]=useState<Record<string,Preview|null>>({}),[chosen,setChosen]=useState<CatalogSelection>(),[saving,setSaving]=useState(false),[name,setName]=useState('');
 useEffect(()=>{const c=new AbortController();setBusy(true);setError('');setItems([]);setPreviews({});async function read(){try{const first=await api<Results>(root+'/scenarios?limit=100',{signal:c.signal});const all=[...first.items];for(let offset=100;offset<Math.min(first.total,1000);offset+=100){const next=await api<Results>(root+'/scenarios?limit=100&offset='+offset,{signal:c.signal});all.push(...next.items)}if(!c.signal.aborted){setItems(all);setTotal(first.total)}}catch(e){if(!c.signal.aborted)setError(message(e))}finally{if(!c.signal.aborted)setBusy(false)}}void read();return()=>c.abort()},[reload]);
 const filtered=useMemo(()=>items.filter(x=>(!size||String(x.node_count)===size)&&(!condition||(condition==='low'?x.max_directed_offered_load_ratio<.8:condition==='busy'?x.max_directed_offered_load_ratio>=.8&&x.max_directed_offered_load_ratio<1:x.max_directed_offered_load_ratio>=1))&&(!q||[x.id,x.provenance.archive,x.provenance.graph,x.topology_id,x.routing_id].some(v=>v?.toLowerCase().includes(q.toLowerCase())))),[items,size,condition,q]);
 const groups=useMemo(()=>{const map=new Map<string,Item[]>();for(const x of filtered){const a=map.get(x.topology_id)??[];a.push(x);map.set(x.topology_id,a)}return [...map.entries()].sort((a,b)=>a[1][0].node_count-b[1][0].node_count||a[0].localeCompare(b[0]))},[filtered]);
 const labels=useMemo(()=>{const ids=[...new Set(items.map(x=>x.topology_id))].sort();return new Map(ids.map((id,i)=>[id,'Topology '+String(i+1).padStart(2,'0')]))},[items]);
 const visible=useMemo(()=>group?filtered.filter(x=>x.topology_id===group).sort((a,b)=>sort==='load'?a.max_directed_offered_load_ratio-b.max_directed_offered_load_ratio:sort==='busy'?b.max_directed_offered_load_ratio-a.max_directed_offered_load_ratio:a.workload_intensity-b.workload_intensity):[],[filtered,group,sort]);
 useEffect(()=>{const c=new AbortController();async function load(){for(let i=0;i<groups.length;i+=3){if(c.signal.aborted)return;await Promise.all(groups.slice(i,i+3).map(async ([key,rows])=>{try{const p=await api<Preview>(root+'/scenarios/'+encodeURIComponent(rows[0].id)+'/preview',{signal:c.signal});if(!c.signal.aborted)setPreviews(v=>({...v,[key]:p}))}catch{if(!c.signal.aborted)setPreviews(v=>({...v,[key]:null}))}}))}}if(!group)void load();return()=>c.abort()},[groups,group]);
 async function inspect(item:Item,direct=false){setError('');setSaving(true);try{const r=await api<{document:GnnetDocument}>(root+'/scenarios/'+encodeURIComponent(item.id));const selection:CatalogSelection={id:item.id,document:r.document,topologyLabel:labels.get(item.topology_id),baselines:items.filter(x=>x.topology_id===item.topology_id).map(x=>({id:x.id,row:x.provenance.row,load:x.max_directed_offered_load_ratio,intensity:x.workload_intensity,active:x.active_flows,hops:x.max_active_route_hops}))};if(direct){onOpen(selection,'What-If Analysis');setChosen(undefined)}else setChosen(selection);setName('GNNet '+item.node_count+' routers · row '+item.provenance.row)}catch(e){setError(message(e))}finally{setSaving(false)}}
 async function save(){if(!chosen||!name.trim())return;setSaving(true);try{const p=await api<Snapshot>(root+'/scenarios/'+encodeURIComponent(chosen.id)+'/projects',{method:'POST',body:JSON.stringify({name:name.trim(),description:'Saved from Dataset Explorer'})});setChosen(undefined);onProject(p.id)}catch(e){setError(message(e))}finally{setSaving(false)}}
 function open(destination:'Network Analyzer'|'Performance Prediction'|'What-If Analysis'){if(chosen){onOpen(chosen,destination);setChosen(undefined)}}
 function reset(){setSize('');setCondition('');setQ('');setGroup('');setPage(0)}
 return <div className="rv-page sr-page"><header className="sr-heading"><div><small>STUDIO / NETWORK COLLECTION</small><h1>Choose a network</h1><p>Start with a small practice network or explore real GNNet research configurations.</p></div><div className="sr-count"><strong>{new Set(items.map(x=>x.topology_id)).size}</strong> GNNet topologies <strong>{total.toLocaleString()}</strong> GNNet scenarios</div></header>
 <div className="rv-tabs"><button className="control" aria-pressed={collection==='starter'} onClick={()=>setCollection('starter')}>Starter networks · 3–7 routers</button><button className="control" aria-pressed={collection==='research'} onClick={()=>setCollection('research')}>GNNet research · 25–50 routers</button></div>
 {collection==='starter'?<StarterNetworks onStarter={onStarter}/>:<>
 <div className="sr-filters"><label>Network size<select value={size} onChange={e=>{setSize(e.target.value);setGroup('');setPage(0)}}><option value="">All sizes</option>{[25,30,35,40,45,50].map(n=><option key={n} value={n}>{n} routers</option>)}</select></label><label>Traffic condition<select value={condition} onChange={e=>{setCondition(e.target.value);setGroup('');setPage(0)}}><option value="">All conditions</option><option value="low">Below 80% peak load</option><option value="busy">80% to below 100%</option><option value="overload">At least 100%</option></select></label><label>Search<input value={q} placeholder="Topology, archive or scenario ID" onChange={e=>{setQ(e.target.value);setGroup('');setPage(0)}}/></label><button className="control" onClick={reset}>Clear filters</button></div>
 {error&&<p role="alert" className="inline-error">{error}</p>}
 {busy?<p role="status">Reading the local catalog…</p>:!items.length?<section className="rv-panel"><h2>Catalog is empty</h2><p>The backend returned no permitted scenarios. Check the configured database and warehouse directory, then retry.</p><button className="control" onClick={()=>setReload(v=>v+1)}>Retry connection</button></section>:<>
 {items.length<total&&<p>Showing the first {items.length} catalog records. Larger catalogs require server-side topology grouping.</p>}
 {group?<><div className="sr-list-head"><button className="control" onClick={()=>{setGroup('');setPage(0)}}>← All topologies</button><h2>{labels.get(group)} · {visible.length} configurations</h2><label>Sort<select value={sort} onChange={e=>{setSort(e.target.value);setPage(0)}}><option value="load">Lowest peak load</option><option value="busy">Highest peak load</option><option value="intensity">Traffic intensity</option></select></label></div><div className="sr-table"><table><thead><tr><th>Scenario</th><th>Active flows</th><th>Traffic intensity</th><th>Peak offered load</th><th>Max hops</th><th/></tr></thead><tbody>{visible.slice(page*15,page*15+15).map(x=><tr key={x.id}><td><strong>Row {x.provenance.row}</strong><small>{x.id.slice(0,12)}</small></td><td>{x.active_flows.toLocaleString()}</td><td>{Number(x.workload_intensity.toPrecision(4))}</td><td><span className={'sr-load '+(x.max_directed_offered_load_ratio>=1?'sr-hot':'')} >{(x.max_directed_offered_load_ratio*100).toFixed(1)}%</span></td><td>{x.max_active_route_hops}</td><td><button className="control" disabled={saving} onClick={()=>void inspect(x)}>Inspect <ArrowRight size={14}/></button></td></tr>)}</tbody></table></div><div className="rv-pagination"><button className="control" disabled={!page} onClick={()=>setPage(v=>v-1)}>Previous</button><span>{page*15+1}–{Math.min((page+1)*15,visible.length)} of {visible.length}</span><button className="control" disabled={(page+1)*15>=visible.length} onClick={()=>setPage(v=>v+1)}>Next</button></div></>:<><div className="sr-list-head"><h2>{groups.length} matching topologies</h2><span>{filtered.length} configurations</span></div><div className="sr-topologies rc-gallery">{groups.map(([id,rows])=>{const p=previews[id],loads=rows.map(x=>x.max_directed_offered_load_ratio);return <article className="sr-topology rc-topology-card" key={id}><div className="sr-topology-title"><strong>{labels.get(id)}</strong><span>{rows[0].node_count} routers</span></div>{p?<NetworkPicture document={{nodes:p.nodes,links:p.links,flows:[]}} thumbnail/>:<div className="rv-thumbnail-pending">{p===null?'Preview unavailable':'Loading topology…'}</div>}<div className="sr-topology-info"><strong>{rows.length} configurations</strong><span>{(Math.min(...loads)*100).toFixed(0)}–{(Math.max(...loads)*100).toFixed(0)}% peak offered load</span><span>{new Set(rows.map(x=>x.routing_id)).size} routing configurations</span><div className="rc-gallery-actions"><button className="action" disabled={saving} onClick={()=>void inspect(representativeBaseline(rows),true)}>Open experiment <ArrowRight size={16}/></button><button className="control" disabled={saving} onClick={()=>{setGroup(id);setPage(0)}}>Browse configurations</button></div></div></article>})}</div>{!groups.length&&<p>No topologies match these filters.</p>}</>}
 </>}
 </>}
 {chosen&&<div className="rv-detail-backdrop" onClick={()=>setChosen(undefined)}><section className="rv-panel rv-detail" role="dialog" aria-modal="true" aria-label="Network configuration" onClick={e=>e.stopPropagation()}><div className="rv-list-title"><h2>{chosen.document.nodes.length} routers · row {chosen.document.provenance.row}</h2><button className="control" onClick={()=>setChosen(undefined)}>Close</button></div><NetworkPicture document={chosen.document} load/><p>{chosen.document.links.length} connections · {chosen.document.flows.filter(f=>f.offered_rate>0).length.toLocaleString()} active flows. Highlighted links have offered load at or above capacity, not measured loss.</p><div className="option-group"><button className="action" onClick={()=>open('What-If Analysis')}>Open experiment</button><button className="control" onClick={()=>open('Network Analyzer')}>Analyze network</button><button className="control" onClick={()=>open('Performance Prediction')}>Predict performance</button></div><details><summary>Save independent project</summary><label>Project name<input value={name} onChange={e=>setName(e.target.value)}/></label><button className="control" disabled={saving||!name.trim()} onClick={()=>void save()}>Save</button></details></section></div>}
 </div>
}
