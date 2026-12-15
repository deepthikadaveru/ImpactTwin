import type { StudioDocument, Connection } from './studioTypes';
export type Practice = {document:StudioDocument;downLinks:string[];downRouters:string[]};
export type Path = {nodes:string[];links:string[];cost:number};
export const arcKey=(id:string,reverse:boolean)=>id+(reverse?':r':':f');
export function calculatePractice(p:Practice){
 const d=p.document,live=d.nodes.filter(n=>!p.downRouters.includes(n.id)).map(n=>n.id),allowed=new Set(live);
 const arcs=d.links.flatMap(l=>!allowed.has(l.source)||!allowed.has(l.target)||p.downLinks.includes(l.id)?[]:[{id:arcKey(l.id,false),from:l.source,to:l.target,cost:l.cost,cap:l.capacity_mbps??0},...(l.reverse_cost==null?[]:[{id:arcKey(l.id,true),from:l.target,to:l.source,cost:l.reverse_cost,cap:l.reverse_capacity_mbps??0}])]);
 const adj=new Map(live.map(n=>[n,arcs.filter(a=>a.from===n)]));
 // Small teaching graphs: enumerate simple equal-minimum-cost paths after Dijkstra.
 function paths(source:string,target:string):Path[]{
  if(!allowed.has(source)||!allowed.has(target)||source===target)return [];
  const dist=new Map(live.map(n=>[n,Infinity]));dist.set(source,0);
  const todo=new Set(live);
  while(todo.size){const u=[...todo].sort((a,b)=>dist.get(a)!-dist.get(b)!||a.localeCompare(b))[0];todo.delete(u);if(!Number.isFinite(dist.get(u)))break;for(const a of adj.get(u)??[]){const n=dist.get(u)!+a.cost;if(n<dist.get(a.to)!)dist.set(a.to,n)}}
  if(!Number.isFinite(dist.get(target)))return [];
  const out:Path[]=[];
  function walk(u:string,nodes:string[],links:string[]){if(u===target){out.push({nodes,links,cost:dist.get(target)!});return}for(const a of adj.get(u)??[])if(dist.get(u)!+a.cost===dist.get(a.to)&&dist.get(a.to)!<=dist.get(target)!)walk(a.to,[...nodes,a.to],[...links,a.id])}
  walk(source,[source],[]);return out;
 }
 const loads=new Map(arcs.map(a=>[a.id,0]));
 const flows=d.demands.filter(f=>f.mbps>0).map(f=>{const routes=paths(f.source,f.target);for(const r of routes)for(const id of r.links)loads.set(id,loads.get(id)!+f.mbps/routes.length);return {...f,routes}});
 const links=arcs.map(a=>({...a,demand:loads.get(a.id)!,load:a.cap>0?loads.get(a.id)!/a.cap:null}));
 return {paths,flows,links,reachable:flows.filter(f=>f.routes.length).length,total:flows.length,peak:Math.max(0,...links.map(a=>a.load??0)),overloaded:links.filter(a=>a.load!=null&&a.load>=1).length};
}
export function editLink(d:StudioDocument,id:string,patch:Partial<Connection>):StudioDocument{return {...d,links:d.links.map(l=>l.id===id?{...l,...patch}:l)}}
export type Queue={waiting:number;delivered:number;dropped:number;offered:number;step:number};
export const emptyQueue:Queue={waiting:0,delivered:0,dropped:0,offered:0,step:0};
export function tick(q:Queue,arrivals:number,service:number,buffer:number):Queue{
 const total=q.waiting+arrivals,sent=Math.min(service,total),remaining=total-sent;
 return {waiting:Math.min(buffer,remaining),delivered:q.delivered+sent,dropped:q.dropped+Math.max(0,remaining-buffer),offered:q.offered+arrivals,step:q.step+1};
}
