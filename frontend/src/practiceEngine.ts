import type { StudioDocument, Connection } from './studioTypes';
export type Practice = {document:StudioDocument;downLinks:string[];downRouters:string[]};
export type Path = {nodes:string[];links:string[];cost:number};
export const arcKey=(id:string,reverse:boolean)=>id+(reverse?':r':':f');
export const MAX_DISPLAYED_ROUTES = 8;
export function calculatePractice(p:Practice){
 const d=p.document,live=d.nodes.filter(n=>!p.downRouters.includes(n.id)).map(n=>n.id),allowed=new Set(live);
 const arcs=d.links.flatMap(l=>!allowed.has(l.source)||!allowed.has(l.target)||p.downLinks.includes(l.id)?[]:[{id:arcKey(l.id,false),from:l.source,to:l.target,cost:l.cost,cap:l.capacity_mbps},...(l.reverse_cost==null?[]:[{id:arcKey(l.id,true),from:l.target,to:l.source,cost:l.reverse_cost,cap:l.reverse_capacity_mbps}])]);
 const outgoing = new Map(live.map(id => [id, arcs.filter(arc => arc.from === id)]));
 const incoming = new Map(live.map(id => [id, arcs.filter(arc => arc.to === id)]));
 const trees = new Map<string, ReturnType<typeof createTree>>();
 function createTree(target: string) {
  const distances = new Map(live.map(id => [id, Infinity]));
  distances.set(target, 0);
  const remaining = new Set(live), order: string[] = [];
  while (remaining.size) {
   const router = [...remaining].reduce((best, id) => distances.get(id)! < distances.get(best)! ? id : best);
   const distance = distances.get(router)!;
   if (!Number.isFinite(distance)) break;
   remaining.delete(router);
   order.push(router);
   for (const arc of incoming.get(router) ?? []) {
    if (distance + arc.cost < distances.get(arc.from)!) distances.set(arc.from, distance + arc.cost);
   }
  }
  const next = new Map<string, typeof arcs>(), suffixes = new Map([[target, 1n]]);
  for (const id of order.slice(1)) {
   const eligible = (outgoing.get(id) ?? []).filter(a => distances.get(id) === a.cost + distances.get(a.to)!);
   next.set(id, eligible);
   suffixes.set(id, eligible.reduce((sum, a) => sum + suffixes.get(a.to)!, 0n));
  }
  return {order, distances, next, suffixes};
 }
 type RouteReview = {paths: Path[]; count: bigint; fingerprint: string; shares: {arc: typeof arcs[number]; share: number}[]};
 const reviews = new Map<string, RouteReview>();
 function route(source: string, target: string): RouteReview {
  if (!allowed.has(source) || !allowed.has(target) || source === target)
   return {paths: [], count: 0n, fingerprint: '', shares: []};
  const key = JSON.stringify([source, target]);
  const cached = reviews.get(key);
  if (cached) return cached;
  const tree = trees.get(target) ?? createTree(target);
  trees.set(target, tree);
  const count = tree.suffixes.get(source) ?? 0n;
  const paths: Path[] = [], shares: {arc: typeof arcs[number]; share: number}[] = [];
  if (count) {
   // Count every equal-cost path for load, and enumerate only a bounded preview.
   const prefixes = new Map([[source, 1n]]);
   for (const id of [...tree.order].reverse()) {
    const prefix = prefixes.get(id);
    if (!prefix) continue;
    for (const arc of tree.next.get(id) ?? []) {
     shares.push({arc, share: Number(prefix * tree.suffixes.get(arc.to)!) / Number(count)});
     prefixes.set(arc.to, (prefixes.get(arc.to) ?? 0n) + prefix);
    }
   }
   function preview(id: string, nodes: string[], links: string[]) {
    if (paths.length >= MAX_DISPLAYED_ROUTES) return;
    if (id === target) {
     paths.push({nodes, links, cost: tree.distances.get(source)!});
     return;
    }
    for (const arc of tree.next.get(id) ?? []) preview(arc.to, [...nodes, arc.to], [...links, arc.id]);
   }
   preview(source, [source], []);
  }
  const fingerprint = shares.map(({arc}) => JSON.stringify([arc.from, arc.to])).sort().join('|');
  const result = {paths, count, fingerprint, shares};
  reviews.set(key, result);
  return result;
 }
 const paths = (source: string, target: string) => route(source, target).paths;
 const loads=new Map(arcs.map(a=>[a.id,0]));
 const flows=d.demands.filter(f=>f.mbps>0).map(f=>{
  const review = route(f.source, f.target);
  for (const {arc, share} of review.shares) loads.set(arc.id, loads.get(arc.id)! + f.mbps * share);
  return {...f, routes: review.paths, routeCount: review.count, routeFingerprint: review.fingerprint};
 });
 const links=arcs.map(a=>({...a,demand:loads.get(a.id)!,load:a.cap!=null?loads.get(a.id)!/a.cap:null}));
 return {route,paths,flows,links,reachable:flows.filter(f=>f.routes.length).length,total:flows.length,peak:Math.max(0,...links.map(a=>a.load??0)),overloaded:links.filter(a=>a.load!=null&&a.load>=1).length};
}
export function editLink(d:StudioDocument,id:string,patch:Partial<Connection>):StudioDocument{return {...d,links:d.links.map(l=>l.id===id?{...l,...patch}:l)}}
export type Queue={waiting:number;delivered:number;dropped:number;offered:number;step:number};
export const emptyQueue:Queue={waiting:0,delivered:0,dropped:0,offered:0,step:0};
export function tick(q:Queue,arrivals:number,service:number,buffer:number):Queue{
 const total=q.waiting+arrivals,sent=Math.min(service,total),remaining=total-sent;
 return {waiting:Math.min(buffer,remaining),delivered:q.delivered+sent,dropped:q.dropped+Math.max(0,remaining-buffer),offered:q.offered+arrivals,step:q.step+1};
}
