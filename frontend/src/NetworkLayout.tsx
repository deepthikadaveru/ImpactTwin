import type { NetworkDocument } from './studioTypes';

type Graph = Pick<NetworkDocument, 'nodes' | 'links'>;
export type Point = { x: number; y: number };
export type LayoutMode = 'organized' | 'original';
export type NetworkRegion = { id: string; members: string[] };
const order = (a:string,b:string) => a.localeCompare(b,undefined,{numeric:true});
export function adjacency(graph:Graph){
 const map=new Map(graph.nodes.map(n=>[n.id,new Set<string>()]));
 for(const l of graph.links){map.get(l.source)?.add(l.target);map.get(l.target)?.add(l.source);}
 return map;
}
// Deterministic connectivity-based neighborhoods, not claimed physical sites or VLANs.
export function networkRegions(graph:Graph, maximum=16):NetworkRegion[]{
 const neighbors=adjacency(graph), pending=new Set(neighbors.keys()), regions:NetworkRegion[]=[];
 while(pending.size){
  const start=[...pending].sort((a,b)=>(neighbors.get(b)?.size??0)-(neighbors.get(a)?.size??0)||order(a,b))[0];
  const members:string[]=[], queue=[start], seen=new Set(queue);
  for(let i=0;i<queue.length&&members.length<maximum;i++){
   const id=queue[i];if(!pending.delete(id))continue;
   members.push(id);
   for(const next of [...(neighbors.get(id)??[])].sort(order))if(pending.has(next)&&!seen.has(next)){queue.push(next);seen.add(next);}
  }
  regions.push({id:String(regions.length+1),members});
 }
 return regions;
}
// Visualization-only layered arrangement. All original edge identities and directions are retained.
export function organizedPositions(graph:Graph):Map<string,Point>{
 const neighbors=adjacency(graph), remaining=new Set(neighbors.keys()), result=new Map<string,Point>();
 let offset=0;
 while(remaining.size){
  const root=[...remaining].sort((a,b)=>(neighbors.get(b)?.size??0)-(neighbors.get(a)?.size??0)||order(a,b))[0];
  const layers:string[][]=[[root]], seen=new Set([root]);remaining.delete(root);
  for(let depth=0;depth<layers.length;depth++){
   const next:string[]=[];
   for(const id of layers[depth])for(const child of [...(neighbors.get(id)??[])].sort(order))if(!seen.has(child)){seen.add(child);remaining.delete(child);next.push(child);}
   if(next.length)layers.push(next);
  }
  const layerOf=new Map<string,number>();layers.forEach((row,i)=>row.forEach(id=>layerOf.set(id,i)));
  // Barycentric sweeps reduce crossings between consecutive layers; no claim of an optimal embedding.
  for(let sweep=0;sweep<6;sweep++){
   const reverse=sweep%2===1, indexes=new Map<string,number>();
   layers.forEach(row=>row.forEach((id,i)=>indexes.set(id,i)));
   for(let j=1;j<layers.length;j++){
    const depth=reverse?layers.length-1-j:j, previous=depth+(reverse?1:-1);
    const score=(id:string)=>{const related=[...(neighbors.get(id)??[])].filter(n=>layerOf.get(n)===previous);return related.length?related.reduce((s,n)=>s+(indexes.get(n)??0),0)/related.length:indexes.get(id)??0;};
    layers[depth].sort((a,b)=>score(a)-score(b)||order(a,b));
    layers[depth].forEach((id,i)=>indexes.set(id,i));
   }
  }
  const width=Math.max(...layers.map(row=>row.length))*115;
  layers.forEach((row,depth)=>row.forEach((id,i)=>result.set(id,{x:offset+(width-row.length*115)/2+i*115,y:depth*125})));
  offset+=width+170;
 }
 return result;
}

export function DeviceGlyph({ kind='router', size=38 }: {kind?:'router'|'endpoint';size?:number}){
 return <svg width={size} height={size*.8} viewBox="0 0 48 38" aria-hidden="true" className="rv-device-glyph">
 {kind==='router'?<>
 <path d="M3 11V25C3 37 45 37 45 25V11" fill="#39765A" stroke="#183A34" strokeWidth="1.4"/>
 <ellipse cx="24" cy="11" rx="21" ry="9" fill="#B6DCB7" stroke="#183A34" strokeWidth="1.4"/>
 <path d="M10 11H38M24 4V18M10 11l5-3m-5 3 5 3m23-3-5-3m5 3-5 3M24 4l-4 3m4-3 4 3m-4 11-4-3m4 3 4-3" stroke="#183A34" strokeWidth="1.5" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
 <circle cx="12" cy="25" r="1.8" fill="#DDF2D6"/><circle cx="18" cy="27" r="1.8" fill="#DDF2D6"/>
 </>:<>
 <rect x="4" y="2" width="40" height="28" rx="3" fill="#39765A" stroke="#183A34"/>
 <rect x="8" y="6" width="32" height="20" rx="1" fill="#D8E9DC"/><path d="M24 30v5M15 36h18" stroke="#183A34" strokeWidth="3" strokeLinecap="round"/>
 </>}
 </svg>;
}
