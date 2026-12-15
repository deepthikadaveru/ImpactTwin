import type { compareImpact, ImpactResult } from './practiceImpact';
import { arcKey, type Queue } from './practiceEngine';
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
 <header><small>LIVE IMPACT · ORIGINAL → PROPOSED</small><h3>{headline}</h3><p>All results update together, regardless of which control you edit.</p></header>
 <div className="pg-impact-strip">{[
 ['Peak offered load',percent(i.oldPeak),percent(i.newPeak)],
 ['Traffic offered',rate(i.oldDemand),rate(i.newDemand)],
 ['Reachable active flows',i.oldReachable+'/'+i.oldTotal,i.newReachable+'/'+i.newTotal],
 ['At / above capacity',String(i.oldOverloaded),String(i.newOverloaded)]
 ].map(([title,old,next])=><div key={title}><small>{title}</small><span>{old} →</span><strong>{next}</strong></div>)}</div>
 <div className="pg-impact-stories">
 <article><h4>01 · Where does data go?</h4><p>{name(source)} → {name(target)}: {source===target?'Choose different endpoints.':newRoutes.length?path(newRoutes[0].nodes)+' · cost '+newRoutes[0].cost:'No available route.'}</p><p>{source!==target&&(sameRoutes?'The preferred path set is unchanged.':oldRoutes.length?'Previously: '+path(oldRoutes[0].nodes)+'.':'Previously unreachable.')}{newRoutes.length>1?' '+newRoutes.length+' equal-cost paths; our teaching calculation shares demand equally.':''} {i.rerouted.length} existing active flows changed paths.</p></article>
 <article><h4>02 · Can the links handle the traffic?</h4><p>{worst?'Busiest direction: '+name(worst.from)+' → '+name(worst.to)+'. '+rate(worst.demand)+' is offered to '+rate(worst.cap)+' capacity ('+percent(worst.load)+').':'No available directed links.'}</p><p>{worst&&worst.demand>worst.cap?'Demand exceeds capacity by '+rate(worst.demand-worst.cap)+'.':worst?'The busiest direction has '+rate(Math.max(0,worst.cap-worst.demand))+' spare capacity.':''} Peak load changed by {fmt(peakDelta)} percentage points.</p></article>
 <article><h4>03 · Who is affected?</h4><p>{i.newReachable} of {i.newTotal} active flows have a route. {rate(i.newBlocked)} of offered traffic has no route (before: {rate(i.oldBlocked)}).</p><p>{i.added} connections added · {i.removed} removed · {i.disconnected.length} existing flows newly disconnected. Removed or zero-rate traffic is not counted as a connectivity failure.</p></article>
 <article><h4>04 · What about performance?</h4><p>{i.newPeak>1?'Some links have more offered demand than capacity. Persistent excess can create queues and overflow.':i.newPeak===1?'At least one direction has no spare capacity; bursts can still cause waiting.':'Configured demand is below capacity on all available directions; bursts may still cause queues.'}</p><p>{peakDelta< -1e-8?'Reduced peak load can relieve pressure, but does not prove a delay or loss reduction.':'A routing or load change alone cannot establish a numerical delay or loss estimate.'} No validated GNN forecast for these small networks.</p></article>
 </div>
 {selectedArcs.length>0&&<details className="pg-impact-detail"><summary>Inspect selected connection · both directions</summary><div className="pg-impact-table"><table><thead><tr><th>Direction</th><th>Capacity</th><th>Offered traffic</th><th>Load</th></tr></thead><tbody>{selectedArcs.map(({old,next})=><tr key={(next??old)!.id}><th>{name((next??old)!.from)} → {name((next??old)!.to)}</th><td>{rate(old?.cap)} → {rate(next?.cap)}</td><td>{rate(old?.demand)} → {rate(next?.demand)}</td><td>{percent(old?.load)} → {percent(next?.load)}</td></tr>)}</tbody></table></div></details>}
 <details className="pg-impact-detail"><summary>{changed.length} traffic flows changed · {i.directions.length} directed connections changed</summary>
 {changed.length?changed.map(f=><div className="pg-impact-flow" key={f.source+':'+f.target}><button className="pg-flow-focus" onClick={()=>onFocus(f.source,f.target)}>{name(f.source)} → {name(f.target)}</button><span>{rate(f.oldRate)} → {rate(f.newRate)}</span><p>{f.oldRoutes.length?path(f.oldRoutes[0].nodes):'No active route'} → {f.newRoutes.length?path(f.newRoutes[0].nodes):'No active route'}</p></div>):<p>No active traffic rates, preferred routes or path costs changed.</p>}
 <div className="pg-impact-table"><table><thead><tr><th>Direction</th><th>Cost</th><th>Capacity</th><th>Demand</th><th>Load</th></tr></thead><tbody>{i.directions.map(a=><tr key={a.id}><th><button className="pg-flow-focus" disabled={!a.next} onClick={()=>onLink(a.id.slice(0,-2))}>{name(a.from)} → {name(a.to)}</button></th><td>{a.old?.cost??'—'} → {a.next?.cost??'—'}</td><td>{rate(a.old?.cap)} → {rate(a.next?.cap)}</td><td>{rate(a.old?.demand)} → {rate(a.next?.demand)}</td><td>{percent(a.old?.load)} → {percent(a.next?.load)}</td></tr>)}</tbody></table></div></details>
 {queueMode&&<article className="pg-queue-impact"><h4>Separate queue teaching simulation</h4><p>Each step offers {arrivals} packets, serves up to {service}, and buffers up to {buffer}. {queue.delivered} served · {queue.waiting} waiting · {queue.dropped} dropped · {fmt(queue.offered?100*queue.dropped/queue.offered:0)}% loss. These packet counts are not a prediction of the network above.</p></article>}
 <p className="pg-impact-foot">Calculated routes and offered load, not measured utilization, throughput or recovery time. Equal-cost path sharing is a teaching assumption.</p>
 </section>
}
