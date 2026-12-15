import { calculatePractice, type Practice } from './practiceEngine';
export type ImpactResult=ReturnType<typeof calculatePractice>;
const pair=(s:string,t:string)=>JSON.stringify([s,t]);
const routesKey=(r:ReturnType<ImpactResult['paths']>)=>r.map(p=>p.nodes.join('/')).sort().join('|');
export function compareImpact(baseline:Practice,proposal:Practice,before:ImpactResult,after:ImpactResult){
 const keys=new Map<string,{source:string;target:string}>();
 for(const f of [...baseline.document.demands,...proposal.document.demands])keys.set(pair(f.source,f.target),f);
 const flows=[...keys.values()].map(({source,target})=>{
  const old=before.flows.find(f=>f.source===source&&f.target===target),next=after.flows.find(f=>f.source===source&&f.target===target);
  const oldRoutes=old?.routes??[],newRoutes=next?.routes??[];
  const oldRate=old?.mbps??0,newRate=next?.mbps??0;
  return {source,target,oldRate,newRate,oldRoutes,newRoutes,rerouted:oldRate>0&&newRate>0&&oldRoutes.length>0&&newRoutes.length>0&&routesKey(oldRoutes)!==routesKey(newRoutes),disconnected:oldRate>0&&newRate>0&&oldRoutes.length>0&&!newRoutes.length,restored:oldRate>0&&newRate>0&&!oldRoutes.length&&newRoutes.length,changed:oldRate!==newRate||routesKey(oldRoutes)!==routesKey(newRoutes)||oldRoutes[0]?.cost!==newRoutes[0]?.cost};
 });
 const arcKeys=new Set([...before.links,...after.links].map(a=>a.id));
 const directions=[...arcKeys].map(id=>{const old=before.links.find(a=>a.id===id),next=after.links.find(a=>a.id===id);return {id,from:(next??old)!.from,to:(next??old)!.to,old,next}}).filter(a=>!a.old||!a.next||a.old.cost!==a.next.cost||a.old.cap!==a.next.cap||Math.abs(a.old.demand-a.next.demand)>1e-8);
 const total=(r:ImpactResult)=>r.flows.reduce((s,f)=>s+f.mbps,0);
 const blocked=(r:ImpactResult)=>r.flows.filter(f=>!f.routes.length).reduce((s,f)=>s+f.mbps,0);
 const oldIds=new Set(baseline.document.links.map(l=>l.id)),newIds=new Set(proposal.document.links.map(l=>l.id));
 return {flows,directions,rerouted:flows.filter(f=>f.rerouted),disconnected:flows.filter(f=>f.disconnected),restored:flows.filter(f=>f.restored),oldDemand:total(before),newDemand:total(after),oldBlocked:blocked(before),newBlocked:blocked(after),added:proposal.document.links.filter(l=>!oldIds.has(l.id)).length,removed:baseline.document.links.filter(l=>!newIds.has(l.id)).length,oldPeak:before.peak,newPeak:after.peak,oldOverloaded:before.overloaded,newOverloaded:after.overloaded,oldReachable:before.reachable,newReachable:after.reachable,oldTotal:before.total,newTotal:after.total};
}
