import type { compareImpact, ImpactResult } from './practiceImpact';
import { arcKey, type Queue } from './practiceEngine';
import { MetricStrip } from './VisualWorkspace';
const fmt=(n:number)=>Number(n.toFixed(2)).toLocaleString();
const name=(s:string)=>s.toUpperCase();
const percent=(v:number|null|undefined)=>v==null?'—':fmt(v*100)+'%';
const rate=(v:number|undefined)=>v==null?'—':fmt(v)+' Mb/s';
const path=(r:string[])=>r.map(name).join(' → ');
type Props={impact:ReturnType<typeof compareImpact>;before:ImpactResult;result:ImpactResult;source:string;target:string;selected?:string;queue:Queue;queueMode:boolean;arrivals:number;service:number;buffer:number;onFocus:(s:string,t:string)=>void;onLink:(id:string)=>void};
export default function ImpactReport({impact:i,before,result,source,target,selected,queue,queueMode,arrivals,service,buffer,onFocus,onLink}:Props){
 const oldRoutes=before.paths(source,target),newRoutes=result.paths(source,target);
 const changed=i.flows.filter(f=>f.changed),worst=[...result.links].filter(a=>a.load!=null).sort((a,b)=>b.load!-a.load!)[0];
 const sameRoutes=oldRoutes.map(r=>r.nodes.join('/')).sort().join('|')===newRoutes.map(r=>r.nodes.join('/')).sort().join('|');
 const selectedArcs=[false,true].map(reverse=>({old:before.links.find(a=>a.id===arcKey(selected??'',reverse)),next:result.links.find(a=>a.id===arcKey(selected??'',reverse))})).filter(a=>a.old||a.next);
 const peakDelta=(i.newPeak-i.oldPeak)*100;
 const changedAnything=i.directions.length>0||changed.length>0||i.added>0||i.removed>0;
 const headline=i.disconnected.length?'Some traffic has lost its route':i.newOverloaded>i.oldOverloaded?'Your change creates more busy connections':peakDelta>1e-8?'Traffic pressure has increased':peakDelta< -1e-8?'Traffic pressure has decreased':i.rerouted.length?'Traffic is taking different routes':changedAnything?'Configuration changed; peak load is unchanged':'This is your starting network';
 return <section className="pg-unified-impact" aria-label="Live impact of your changes" aria-live="polite">
 <header className="vx-impact-heading"><small>LIVE IMPACT</small><h3>{headline}</h3></header>
 <MetricStrip items={[{label:'Peak load',value:percent(i.newPeak),before:percent(i.oldPeak),warning:i.newPeak>1},{label:'Offered traffic',value:rate(i.newDemand),before:rate(i.oldDemand)},{label:'Reachable flows',value:i.newReachable+'/'+i.newTotal,before:i.oldReachable+'/'+i.oldTotal},{label:'Busy directions',value:String(i.newOverloaded),before:String(i.oldOverloaded),warning:i.newOverloaded>0}]}/>
 <div className="vx-outcomes"><div><b>Routing</b><span>{source===target?'Select endpoints':newRoutes.length?path(newRoutes[0].nodes):'Unreachable'}</span><small>{sameRoutes?'Path unchanged':'Path changed'} · cost {oldRoutes[0]?.cost??'—'} → {newRoutes[0]?.cost??'—'}</small></div><div><b>Capacity pressure</b><span>{worst?name(worst.from)+' → '+name(worst.to)+' · '+percent(worst.load):'No live links'}</span><small>{worst?rate(worst.demand)+' / '+rate(worst.cap):''}</small></div><div><b>Traffic impact</b><span>{i.rerouted.length} rerouted · {i.disconnected.length} disconnected</span><small>{rate(i.newBlocked)} without a route</small></div><div><b>Performance risk</b><span>{i.newPeak>1?'Queueing / overflow risk':i.newPeak===1?'No spare capacity':'Demand fits capacity'}</span><small>Numerical delay/loss not validated</small></div></div>
  {selectedArcs.length>0&&<details className="pg-impact-detail"><summary>Inspect selected connection · both directions</summary><div className="pg-impact-table"><table><thead><tr><th>Direction</th><th>Capacity</th><th>Offered traffic</th><th>Load</th></tr></thead><tbody>{selectedArcs.map(({old,next})=><tr key={(next??old)!.id}><th>{name((next??old)!.from)} → {name((next??old)!.to)}</th><td>{rate(old?.cap)} → {rate(next?.cap)}</td><td>{rate(old?.demand)} → {rate(next?.demand)}</td><td>{percent(old?.load)} → {percent(next?.load)}</td></tr>)}</tbody></table></div></details>}
 <details className="pg-impact-detail"><summary>{changed.length} traffic flows changed · {i.directions.length} directed connections changed</summary>
 {changed.length?changed.map(f=><div className="pg-impact-flow" key={f.source+':'+f.target}><button className="pg-flow-focus" onClick={()=>onFocus(f.source,f.target)}>{name(f.source)} → {name(f.target)}</button><span>{rate(f.oldRate)} → {rate(f.newRate)}</span><p>{f.oldRoutes.length?path(f.oldRoutes[0].nodes):'No active route'} → {f.newRoutes.length?path(f.newRoutes[0].nodes):'No active route'}</p></div>):<p>No active traffic rates, preferred routes or path costs changed.</p>}
 <div className="pg-impact-table"><table><thead><tr><th>Direction</th><th>Cost</th><th>Capacity</th><th>Demand</th><th>Load</th></tr></thead><tbody>{i.directions.map(a=><tr key={a.id}><th><button className="pg-flow-focus" disabled={!a.next} onClick={()=>onLink(a.id.slice(0,-2))}>{name(a.from)} → {name(a.to)}</button></th><td>{a.old?.cost??'—'} → {a.next?.cost??'—'}</td><td>{rate(a.old?.cap)} → {rate(a.next?.cap)}</td><td>{rate(a.old?.demand)} → {rate(a.next?.demand)}</td><td>{percent(a.old?.load)} → {percent(a.next?.load)}</td></tr>)}</tbody></table></div></details>
 {queueMode&&<article className="pg-queue-impact"><h4>Teaching queue · separate simulation</h4><MetricStrip items={[{label:"Served",value:String(queue.delivered)},{label:"Waiting",value:String(queue.waiting)},{label:"Dropped",value:String(queue.dropped)}]}/></article>}
 <p className="pg-impact-foot">Calculated routes and offered load, not measured utilization, throughput or recovery time. Equal-cost path sharing is a teaching assumption.</p>
 </section>
}
