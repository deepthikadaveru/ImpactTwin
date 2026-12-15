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
 const reachable=new Map<string,Set<string>>();
 function canReach(s:string,t:string){if(routers.has(s)||routers.has(t))return false;if(!reachable.has(s)){const seen=new Set([s]),q=[s];for(let i=0;i<q.length;i++)for(const n of adj.get(q[i])??[])if(!seen.has(n)){seen.add(n);q.push(n)}reachable.set(s,seen)}return reachable.get(s)!.has(t)}
 const alternatives=interrupted.filter(f=>canReach(f.route[0],f.route.at(-1)!)).length;
 // With failures, keep archived route demand as a reference only. Never silently redistribute.
 return {document,active,interrupted,alternatives,blocked:interrupted.length-alternatives,failedDirections:document.links.flatMap(l=>[directionKey(l.source,l.target),...(l.reverse?[directionKey(l.target,l.source)]:[])]).filter(k=>{const [s,t]=JSON.parse(k) as [string,string];return unavailable(s,t)}),hasFailure:e.failed.length>0||e.routers.length>0};
}
