import { useState } from 'react';
import type { compareImpact, ImpactResult } from './practiceImpact';
import { arcKey, tick, emptyQueue, type Queue, type Practice } from './practiceEngine';
const fmt=(n:number)=>Number(n.toFixed(2)).toLocaleString();
const name=(s:string)=>s.toUpperCase();
const percent=(v:number|null|undefined)=>v==null?'—':fmt(v*100)+'%';
const rate=(v:number|null|undefined)=>v==null?'—':fmt(v)+' Mb/s';
const path=(r:string[])=>r.map(name).join(' → ');
type Props={baseline:Practice;proposal:Practice;impact:ReturnType<typeof compareImpact>;before:ImpactResult;result:ImpactResult;source:string;target:string;selected?:string;queue:Queue;queueMode:boolean;arrivals:number;service:number;buffer:number;onFocus:(s:string,t:string)=>void;onLink:(id:string)=>void};
function LoadMeter({value}:{value:number}){const tone=value>1?'danger':value>=.8?'caution':'good';return <div className={'pc-load-meter pc-'+tone}><div className="pc-load-number"><strong>{percent(value)}</strong><small>{value>1?'Over capacity':value>=1?'At capacity':value>=.8?'Near capacity':'Spare capacity'}</small></div><div className="pc-load-track" aria-hidden="true"><i style={{width:Math.min(100,value*100)+'%'}}/></div></div>}
function Value({before,after}:{before:string;after:string}){return <span className={before!==after?'pc-value pc-changed':'pc-value'}>{before}<span aria-hidden="true"> → </span><b>{after}</b></span>}
export default function ImpactReport({baseline,proposal,impact:i,before,result,source,target,selected,queue,arrivals,service,buffer,onFocus,onLink}:Props){
 const [details,setDetails]=useState('links'),[changedOnly,setChangedOnly]=useState(false),[page,setPage]=useState(0);const pageSize=16;
 const oldRoute=before.route(source,target),newRoute=result.route(source,target);
 const oldRoutes=oldRoute.paths,newRoutes=newRoute.paths;
 const routes=(r:typeof oldRoutes,count:bigint)=>r.length?r.map(x=>path(x.nodes)).join(' / ')+(count>r.length?` (+${count-BigInt(r.length)} more)`:''):'No route';
 const bottleneck=(r:typeof oldRoute)=>r.shares.length&&r.shares.every(({arc})=>arc.cap!=null)
   ?rate(Math.min(...r.shares.map(({arc})=>arc.cap!))):'—';
 const busiest=(r:ImpactResult)=>[...r.links].sort((a,b)=>(b.load??-1)-(a.load??-1))[0];
 const busyName=(r:ImpactResult)=>{const a=busiest(r);return a?name(a.from)+' → '+name(a.to):'None'};
 const risk=(r:ImpactResult)=>r.peak>1?'Excess demand':r.links.some(a=>a.load==null&&a.demand>0)?'Capacity unknown':r.peak===1?'At capacity':'Demand fits';
 const rows:[string,string,string][]=[
 ['Preferred route',routes(oldRoutes,oldRoute.count),routes(newRoutes,newRoute.count)],
 ['Routing cost',String(oldRoutes[0]?.cost??'—'),String(newRoutes[0]?.cost??'—')],
 ['Minimum path link capacity',bottleneck(oldRoute),bottleneck(newRoute)],
 ['Total offered traffic',rate(i.oldDemand),rate(i.newDemand)],
 ['Peak offered load',percent(i.oldPeak),percent(i.newPeak)],
 ['Busiest direction',busyName(before),busyName(result)],
 ['Reachable active flows',i.oldReachable+'/'+i.oldTotal,i.newReachable+'/'+i.newTotal],
 ['At / above capacity',String(i.oldOverloaded),String(i.newOverloaded)],
 ['Traffic without a route',rate(i.oldBlocked),rate(i.newBlocked)],
 ['Queueing risk',risk(before),risk(result)]
 ];
 const delta=(a:number,b:number,suffix='')=>Math.abs(b-a)<1e-8?'No change':(b>a?'+':'−')+fmt(Math.abs(b-a))+suffix;
 const changeText:Record<string,string>={'Routing cost':oldRoutes.length&&newRoutes.length?delta(oldRoutes[0].cost,newRoutes[0].cost):'Route availability','Total offered traffic':delta(i.oldDemand,i.newDemand,' Mb/s'),'Peak offered load':delta(i.oldPeak*100,i.newPeak*100,' pp'),'At / above capacity':delta(i.oldOverloaded,i.newOverloaded),'Traffic without a route':delta(i.oldBlocked,i.newBlocked,' Mb/s')};
 const tone=(title:string,a:string,b:string)=>{if(a===b)return '';if(title==='Peak offered load')return i.newPeak>1?'danger':i.newPeak<i.oldPeak?'good':i.newPeak>=.8?'caution':'changed';if(title==='Traffic without a route')return i.newBlocked>i.oldBlocked?'danger':'good';if(title==='At / above capacity')return i.newOverloaded>i.oldOverloaded?'caution':'good';if(title==='Queueing risk')return result.peak>1?'danger':result.peak>=1?'caution':'good';if(title==='Reachable active flows')return i.disconnected.length?'danger':i.restored.length?'good':'changed';return 'changed'};
 const linkIds=[...new Set([...baseline.document.links,...proposal.document.links].map(l=>l.id))];
 const pairs=linkIds.flatMap(id=>[false,true].map(rev=>{
 const oldLink=baseline.document.links.find(l=>l.id===id),newLink=proposal.document.links.find(l=>l.id===id),l=(newLink??oldLink)!;
 const old=before.links.find(a=>a.id===arcKey(id,rev)),next=result.links.find(a=>a.id===arcKey(id,rev));
 const cost=(x:typeof oldLink)=>x?(rev?x.reverse_cost:x.cost):null;
 const cap=(x:typeof oldLink)=>x?(rev?x.reverse_capacity_mbps:x.capacity_mbps):null;
 const status=(x:typeof oldLink,a:typeof old)=>!x?'Absent':cost(x)==null?'Not configured':a?'Online':'Offline';
 const fields=[[String(cost(oldLink)??'—'),String(cost(newLink)??'—')],[rate(cap(oldLink)),rate(cap(newLink))],[rate(old?.demand),rate(next?.demand)],[percent(old?.load),percent(next?.load)],[status(oldLink,old),status(newLink,next)]];
 return {id,rev,from:rev?l.target:l.source,to:rev?l.source:l.target,fields,changed:fields.some(([a,b])=>a!==b),editable:!!newLink};
 })).filter(r=>!changedOnly||r.changed);
 const trafficRows=i.flows.filter(f=>!changedOnly||f.changed);const routerRows=baseline.document.nodes.filter(n=>!changedOnly||proposal.downRouters.includes(n.id));const count=details==='links'?pairs.length:details==='traffic'?trafficRows.length:details==='routers'?routerRows.length:0;const currentPage=Math.min(page,Math.max(0,Math.ceil(count/pageSize)-1));const visible=<T,>(rows:T[])=>rows.slice(currentPage*pageSize,(currentPage+1)*pageSize);
 const changes:string[]=[];
 for(const id of linkIds){const a=baseline.document.links.find(l=>l.id===id),b=proposal.document.links.find(l=>l.id===id),l=(b??a)!;const title=name(l.source)+' ↔ '+name(l.target);
 if(!a||!b){changes.push(title+(!a?' added':' removed'));continue}
 if(a.cost!==b.cost||a.reverse_cost!==b.reverse_cost)changes.push(title+': routing cost '+a.cost+' / '+(a.reverse_cost??'—')+' → '+b.cost+' / '+(b.reverse_cost??'—'));
 if(a.capacity_mbps!==b.capacity_mbps||a.reverse_capacity_mbps!==b.reverse_capacity_mbps)changes.push(title+': capacity '+rate(a.capacity_mbps)+' / '+rate(a.reverse_capacity_mbps)+' → '+rate(b.capacity_mbps)+' / '+rate(b.reverse_capacity_mbps));
 if(proposal.downLinks.includes(id))changes.push(title+' disconnected');
 }
 for(const n of proposal.downRouters)changes.push(name(n)+' disabled');
 for(const f of i.flows)if(f.oldRate!==f.newRate)changes.push(name(f.source)+' → '+name(f.target)+': offered traffic '+rate(f.oldRate)+' → '+rate(f.newRate));
 if(arrivals!==7||service!==4||buffer!==8)changes.push('Teaching queue: arrivals '+arrivals+', service '+service+', buffer '+buffer);
 let reference=emptyQueue;for(let n=0;n<queue.step;n++)reference=tick(reference,7,4,8);
 const queueRows:[string,string,string][]=[['Arrivals / step','7',String(arrivals)],['Service / step','4',String(service)],['Buffer slots','8',String(buffer)],['Delivered',String(reference.delivered),String(queue.delivered)],['Waiting',String(reference.waiting),String(queue.waiting)],['Dropped',String(reference.dropped),String(queue.dropped)],['Loss',percent(reference.offered?reference.dropped/reference.offered:0),percent(queue.offered?queue.dropped/queue.offered:0)]];
 return <section className="pc-report" aria-label="Before and after comparison">
 <div className="pc-report-head"><h2>Network comparison</h2><span className={changes.length?"pc-count-edited":"pc-count"}>{changes.length} configuration changes</span></div>
 <div className="pc-main-table"><table><thead><tr><th>Metric</th><th>Before</th><th>After</th><th>Difference</th></tr></thead><tbody>{rows.map(([title,a,b])=>{const state=tone(title,a,b);return <tr key={title} className={a!==b?'pc-row-changed':''}><th>{title}</th><td>{title==='Peak offered load'?<LoadMeter value={i.oldPeak}/>:a}</td><td className={state?'pc-cell-'+state:undefined}>{title==='Peak offered load'?<LoadMeter value={i.newPeak}/>:<b>{b}</b>}</td><td className={'pc-difference'+(state?' pc-text-'+state:'')}>{a===b?'Unchanged':changeText[title]??'Changed'}</td></tr>})}</tbody></table></div>
  <div className="pc-change-summary"><h3>What changed?</h3>{changes.length?<ul>{changes.map((c,n)=><li key={n}>{c}</li>)}</ul>:<p>Both configurations are identical. Edit a connection or traffic flow to compare.</p>}<div className="pc-effects"><span><b>{i.rerouted.length}</b> rerouted</span><span className={i.disconnected.length?"pc-text-danger":""}><b>{i.disconnected.length}</b> newly disconnected</span><span><b>{i.directions.length}</b> affected directions</span><span className={i.newPeak>1?"pc-text-danger":i.newPeak<i.oldPeak?"pc-text-good":""}><b>{delta(i.oldPeak*100,i.newPeak*100," pp")}</b> peak load</span></div><small>Load indicates demand relative to capacity, not measured delay or loss.</small></div>
 <section className="pc-config"><h3>All configurations · before vs after</h3><div className="pc-config-tools"><div className="rv-tabs">{['links','traffic','routers','queue'].map(t=><button key={t} className="control" aria-pressed={details===t} onClick={()=>{setDetails(t);setPage(0)}}>{t==='queue'?'Teaching queue':t[0].toUpperCase()+t.slice(1)}</button>)}</div><label><input type="checkbox" checked={changedOnly} onChange={e=>{setChangedOnly(e.target.checked);setPage(0)}}/> Changes only</label></div>
 <div className="pc-main-table">{details==='links'?<table><thead><tr><th>Direction</th><th>Cost</th><th>Capacity</th><th>Traffic</th><th>Load</th><th>Status</th></tr></thead><tbody>{visible(pairs).map(r=><tr key={r.id+String(r.rev)} className={selected===r.id?'pc-selected-row':undefined}><th><button className="pg-flow-focus" disabled={!r.editable} onClick={()=>onLink(r.id)}>{name(r.from)} → {name(r.to)}</button></th>{r.fields.map(([a,b],n)=><td key={n}><Value before={a} after={b}/></td>)}</tr>)}</tbody></table>:details==='traffic'?<table><thead><tr><th>Flow</th><th>Offered rate</th><th>Before route</th><th>After route</th></tr></thead><tbody>{visible(trafficRows).map(f=><tr key={f.source+':'+f.target}><th><button className="pg-flow-focus" onClick={()=>onFocus(f.source,f.target)}>{name(f.source)} → {name(f.target)}</button></th><td><Value before={rate(f.oldRate)} after={rate(f.newRate)}/></td><td>{f.oldRate?routes(f.oldRoutes,f.oldCount):'Inactive'}</td><td className={f.changed?'pc-changed':''}>{f.newRate?routes(f.newRoutes,f.newCount):'Inactive'}</td></tr>)}</tbody></table>:details==='routers'?<table><thead><tr><th>Router</th><th>Before</th><th>After</th></tr></thead><tbody>{visible(routerRows).map(n=><tr key={n.id}><th>{n.name}</th><td>Online</td><td className={proposal.downRouters.includes(n.id)?'pc-changed':''}>{proposal.downRouters.includes(n.id)?'Offline':'Online'}</td></tr>)}</tbody></table>:<table><thead><tr><th>Separate FIFO simulation · {queue.step} steps</th><th>Before</th><th>After</th></tr></thead><tbody>{queueRows.filter(([,a,b])=>!changedOnly||a!==b).map(([title,a,b])=><tr key={title}><th>{title}</th><td>{a}</td><td className={a!==b?'pc-changed':''}>{b}</td></tr>)}</tbody></table>}</div>{details!=='queue'&&<div className="rv-pagination"><button className="control" disabled={currentPage===0} onClick={()=>setPage(currentPage-1)}>Previous</button><span>{count?currentPage*pageSize+1:0}–{Math.min((currentPage+1)*pageSize,count)} of {count}</span><button className="control" disabled={(currentPage+1)*pageSize>=count} onClick={()=>setPage(currentPage+1)}>Next</button></div>}</section>
 </section>
}
