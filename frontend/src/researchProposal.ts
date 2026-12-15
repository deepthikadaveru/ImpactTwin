import type { GnnetDocument } from './studioTypes';
export const directionKey=(s:string,t:string)=>JSON.stringify([s,t]);
export type ResearchEdits={capacities:Record<string,number>;rates:Record<string,number>;failed:string[];routers:string[]};
export const emptyResearchEdits:ResearchEdits={capacities:{},rates:{},failed:[],routers:[]};
export function researchProposal(d:GnnetDocument,e:ResearchEdits){
 const document:GnnetDocument={...d,links:d.links.map(l=>({...l,forward:{...l.forward,bandwidth:e.capacities[directionKey(l.source,l.target)]??l.forward.bandwidth},reverse:l.reverse?{...l.reverse,bandwidth:e.capacities[directionKey(l.target,l.source)]??l.reverse.bandwidth}:null})),flows:d.flows.map(f=>({...f,offered_rate:e.rates[directionKey(f.route[0],f.route.at(-1)!)]??f.offered_rate}))};
 const failed=new Set(e.failed),routers=new Set(e.routers);
 const unavailable=(s:string,t:string)=>failed.has(directionKey(s,t))||routers.has(s)||routers.has(t);
 const active=document.flows.filter(f=>f.offered_rate>0);
 const interrupted=active.filter(f=>f.route.some(n=>routers.has(n))||f.route.slice(1).some((n,i)=>unavailable(f.route[i],n)));
 const adj=new Map<string,string[]>();for(const l of document.links){if(!unavailable(l.source,l.target))adj.set(l.source,[...(adj.get(l.source)??[]),l.target]);if(l.reverse&&!unavailable(l.target,l.source))adj.set(l.target,[...(adj.get(l.target)??[]),l.source])}
 // Explicit hypothetical policy: retain intact archived paths, repair broken paths by minimum hop count.
 // Lexicographic neighbor order breaks ties reproducibly. Not the dataset's routing protocol.
 for(const neighbors of adj.values())neighbors.sort((a,b)=>a<b?-1:a>b?1:0);
 const trees=new Map<string,Map<string,string|null>>();
 function repair(source:string,target:string):string[]|null{
  if(routers.has(source)||routers.has(target))return null;
  let parent=trees.get(source);
  if(!parent){parent=new Map([[source,null]]);const q=[source];for(let i=0;i<q.length;i++)for(const n of adj.get(q[i])??[])if(!parent.has(n)){parent.set(n,q[i]);q.push(n)}trees.set(source,parent)}
  if(!parent.has(target))return null;
  const route:string[]=[];let n:string|null=target;while(n!==null){route.push(n);n=parent.get(n)??null}return route.reverse();
 }
 const interruptedSet=new Set(interrupted);
 const flowResults=document.flows.map(f=>{
  const broken=f.route.some(n=>routers.has(n))||f.route.slice(1).some((n,i)=>unavailable(f.route[i],n));
  const route=f.offered_rate>0&&broken?repair(f.route[0],f.route.at(-1)!):broken?null:f.route;
  return {flow:f,route,status:f.offered_rate<=0?'Inactive' as const:!route?'Unreachable' as const:interruptedSet.has(f)?'Rerouted' as const:'Unchanged' as const};
 });
 const rerouted=flowResults.filter(f=>f.status==='Rerouted'),unreachable=flowResults.filter(f=>f.status==='Unreachable');
 const alternatives=rerouted.length;
 const failedDirections=document.links.flatMap(l=>[directionKey(l.source,l.target),...(l.reverse?[directionKey(l.target,l.source)]:[])]).filter(k=>{const [s,t]=JSON.parse(k) as [string,string];return unavailable(s,t)});
 const routedDocument:GnnetDocument={...document,flows:flowResults.flatMap(f=>f.route&&f.flow.offered_rate>0?[{...f.flow,route:f.route}]:[])};
 return {document,routedDocument,flowResults,active,interrupted,rerouted,unreachable,alternatives,blocked:unreachable.length,blockedRate:unreachable.reduce((sum,f)=>sum+f.flow.offered_rate,0),failedDirections,hasFailure:e.failed.length>0||e.routers.length>0,routingPolicy:'Preserve intact archived routes; repair broken routes with minimum-hop paths (lexicographic tie-break).'};
}
