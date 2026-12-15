import { useMemo, useState } from 'react';
import type { GnnetDocument } from './studioTypes';
import { DeviceGlyph } from './NetworkLayout';
import { ResearchGraph, MetricStrip, LoadBar, compact } from './VisualWorkspace';
export const keyOf=(a:string,b:string)=>JSON.stringify([a,b]);
export const num=(n:number)=>Number(n.toPrecision(5)).toLocaleString();
export function directedLoads(d:GnnetDocument){
 const map=new Map<string,{source:string;target:string;link:string;capacity:number;demand:number;flows:number}>();
 for(const l of d.links){map.set(keyOf(l.source,l.target),{source:l.source,target:l.target,link:l.id,capacity:l.forward.bandwidth,demand:0,flows:0});if(l.reverse)map.set(keyOf(l.target,l.source),{source:l.target,target:l.source,link:l.id,capacity:l.reverse.bandwidth,demand:0,flows:0})}
 for(const f of d.flows)if(f.offered_rate>0)for(let i=1;i<f.route.length;i++){const a=map.get(keyOf(f.route[i-1],f.route[i]));if(a){a.demand+=f.offered_rate;a.flows++}}
 return [...map.values()].map(a=>({...a,load:a.capacity>0?a.demand/a.capacity:null})).sort((a,b)=>(b.load??-1)-(a.load??-1));
}
export type Arc=ReturnType<typeof directedLoads>[number];
export function LoadExplanation({arc}:{arc:Arc}){
 return <div className="sg-insight"><h3>Router {arc.source} → Router {arc.target}</h3><div className="sg-numbers"><div><small>Traffic offered</small><strong>{num(arc.demand)}</strong></div><div><small>Capacity</small><strong>{num(arc.capacity)}</strong></div><div><small>Offered load</small><strong>{arc.load==null?'Unknown':num(arc.load*100)+'%'}</strong></div></div><div className="sg-meter"><span style={{width:Math.min(100,(arc.load??0)*100)+'%',background:arc.load!=null&&arc.load>=1?'#B64A35':'#39765A'}}/></div><p>{arc.load==null?'Capacity is unavailable.':arc.load>1?'Demand exceeds capacity. Packets may wait or be dropped if queues fill.':arc.load===1?'Demand equals capacity; bursts may cause waiting.':'The link has spare capacity relative to its configured offered demand.'}</p><p><b>{arc.flows}</b> active flows use this direction. Load = traffic ÷ capacity × 100. Rates use native GNNet units; this is not measured utilization or loss.</p></div>
}
export function RouteStrip({route,arcs,highlight}:{route:string[];arcs:Arc[];highlight?:string}){
 const map=new Map(arcs.map(a=>[keyOf(a.source,a.target),a]));
 return <div className="sg-route-strip">{route.map((n,i)=><div className="sg-hop" key={i}><div className="sg-hop-device"><DeviceGlyph size={44}/><b>R{n}</b></div>{i<route.length-1&&<div className={'sg-hop-link '+(highlight===keyOf(n,route[i+1])?'sg-hop-highlight':'')}><small>{map.get(keyOf(n,route[i+1]))?.load==null?'—':num(map.get(keyOf(n,route[i+1]))!.load!*100)+'%'}</small><span>⟶</span></div>}</div>)}</div>
}
export function GuidedAnalyzer({document:d,predict,plan}:{document:GnnetDocument;predict:()=>void;plan:(arc?:string)=>void}){
 const arcs=useMemo(()=>directedLoads(d),[d]),active=useMemo(()=>d.flows.filter(f=>f.offered_rate>0),[d]);
 const [selected,setSelected]=useState(arcs[0]?keyOf(arcs[0].source,arcs[0].target):''),[trace,setTrace]=useState(''),[focus,setFocus]=useState(''),[zoom,setZoom]=useState(1);
 const arc=arcs.find(a=>keyOf(a.source,a.target)===selected)??arcs[0];
 const relevant=arc?active.filter(f=>f.route.some((n,i)=>i>0&&keyOf(f.route[i-1],n)===selected)):[];
 const flow=active.find(f=>keyOf(f.route[0],f.route.at(-1)!)===trace);
 function select(k:string){setSelected(k);setTrace('')}
 return <div className="vx-workspace"><header className="vx-heading"><div><small>GNNet / UNDERSTAND</small><h1>Network map</h1><span>{d.nodes.length} routers · {d.links.length} physical links</span></div><button className="action" onClick={predict}>Predict performance</button></header>
 <MetricStrip items={[{label:'Active flows',value:active.length.toLocaleString()},{label:'Peak offered load',value:compact((arcs[0]?.load??0)*100)+'%'},{label:'At / above capacity',value:String(arcs.filter(a=>(a.load??0)>=1).length),warning:arcs.some(a=>(a.load??0)>1)}]}/>
 <div className="vx-columns"><div><div className="vx-toolbar"><label>Focus router<select value={focus} onChange={e=>{setFocus(e.target.value);setZoom(1)}}><option value="">Full network</option>{d.nodes.map(n=><option key={n.id} value={n.id}>R{n.id}</option>)}</select></label><label>Trace flow<select value={trace} onChange={e=>setTrace(e.target.value)}><option value="">All traffic</option>{active.map(f=><option key={keyOf(f.route[0],f.route.at(-1)!)} value={keyOf(f.route[0],f.route.at(-1)!)}>R{f.route[0]} → R{f.route.at(-1)}</option>)}</select></label></div>
 <ResearchGraph key={focus} document={d} arcs={arcs} selected={selected} onSelect={select} route={flow?.route} focus={focus||undefined} zoom={zoom} onZoom={setZoom}/>{flow&&<RouteStrip route={flow.route} arcs={arcs}/>}</div>
 <aside className="vx-inspector"><small>CONNECTION INSPECTOR</small><label>Direction<select value={selected} onChange={e=>select(e.target.value)}>{arcs.map(a=><option key={keyOf(a.source,a.target)} value={keyOf(a.source,a.target)}>R{a.source} → R{a.target} · {compact((a.load??0)*100)}%</option>)}</select></label>{arc&&<><LoadBar demand={arc.demand} capacity={arc.capacity}/><MetricStrip items={[{label:'Flows using link',value:String(arc.flows)},{label:arc.demand>arc.capacity?'Excess demand':'Spare capacity',value:compact(Math.abs(arc.capacity-arc.demand)),warning:arc.demand>arc.capacity}]}/><div className="vx-status">{arc.demand>arc.capacity?'Queueing risk: demand exceeds capacity.':'Configured demand fits capacity.'}</div><button className="action" onClick={()=>plan(selected)}>Try a capacity change</button></>}<h3>Traffic through this link</h3><div className="vx-flow-list">{relevant.slice(0,40).map(f=><button key={keyOf(f.route[0],f.route.at(-1)!)} className="control" onClick={()=>setTrace(keyOf(f.route[0],f.route.at(-1)!))}>R{f.route[0]} → R{f.route.at(-1)} <b>{compact(f.offered_rate)}</b></button>)}</div><small>{relevant.length>40?'First 40 flows · use trace selector for all paths.':''} Archived routes; routing costs not supplied.</small></aside></div></div>
}
