import { useState } from 'react';
import { api } from './api';
import type { StudioDocument, Snapshot } from './studioTypes';
import { DeviceGlyph } from './NetworkLayout';

type Edge=[number,number,number?,number?];
type Spec={name:string;lesson:string;points:number[][];edges:Edge[];demands:[number,number,number][]};
const specs:Spec[]=[
 {name:'First route',lesson:'Follow a packet across two links and change their routing costs.',points:[[60,100],[180,100],[300,100]],edges:[[0,1,10,10],[1,2,10,10]],demands:[[0,2,4]]},
 {name:'Two paths',lesson:'Compare alternate routes, increase a cost or disconnect a connection.',points:[[45,100],[180,35],[180,165],[315,100]],edges:[[0,1,10,10],[1,3,10,10],[0,2,15,10],[2,3,20,10]],demands:[[0,3,6]]},
 {name:'Shared bottleneck',lesson:'Two traffic flows compete for the same limited-capacity connection.',points:[[45,45],[45,155],[175,100],[315,100]],edges:[[0,2,10,20],[1,2,10,20],[2,3,10,10]],demands:[[0,3,7],[1,3,6]]},
 {name:'Star network',lesson:'Explore how a central router connects four neighboring routers.',points:[[180,100],[50,35],[310,35],[50,165],[310,165]],edges:[[0,1],[0,2],[0,3],[0,4]],demands:[[1,2,4],[3,4,5]]},
 {name:'Ring network',lesson:'Find an alternate route around a failed connection.',points:[[180,27],[307,75],[258,170],[102,170],[53,75]],edges:[[0,1],[1,2],[2,3],[3,4],[4,0]],demands:[[0,2,5],[1,3,4]]},
 {name:'Branching tree',lesson:'Find the shared upstream connection and see how traffic accumulates.',points:[[180,28],[100,85],[260,85],[50,165],[145,165],[215,165],[310,165]],edges:[[0,1],[0,2],[1,3],[1,4],[2,5],[2,6]],demands:[[3,5,6],[4,6,7]]},
 {name:'Connected mesh',lesson:'Compare multiple equal-cost routes and see why redundancy matters.',points:[[65,35],[295,35],[65,165],[295,165]],edges:[[0,1],[0,2],[0,3,20],[1,2,20],[1,3],[2,3]],demands:[[0,3,8],[2,1,5]]},
 {name:'Two network regions',lesson:'Investigate a single inter-region bottleneck and its effect on multiple flows.',points:[[40,35],[40,165],[125,100],[235,100],[320,35],[320,165]],edges:[[0,1],[0,2],[1,2],[2,3,10,10],[3,4],[3,5],[4,5]],demands:[[0,4,7],[1,5,6]]}
];
export function starterDocument(s:Spec):StudioDocument{
 return {format:'impacttwin.network.v1',nodes:s.points.map(([x,y],i)=>({id:'r'+(i+1),name:'R'+(i+1),kind:'router',x:x*2,y:y*2})),links:s.edges.map(([a,b,cost=10,capacity=20],i)=>({id:'l'+(i+1),source:'r'+(a+1),target:'r'+(b+1),source_port:'eth'+i,target_port:'eth'+i,cost,reverse_cost:cost,capacity_mbps:capacity,reverse_capacity_mbps:capacity,source_ip:null,target_ip:null})),demands:s.demands.map(([a,b,mbps])=>({source:'r'+(a+1),target:'r'+(b+1),mbps,packet_bytes:1200,protocol:'UDP'}))};
}
export default function StarterNetworks({onProject}:{onProject:(id:string)=>void}){
 const [busy,setBusy]=useState(''),[error,setError]=useState('');
 async function open(s:Spec){setBusy(s.name);setError('');try{const p=await api<Snapshot>('/api/studio/projects',{method:'POST',body:JSON.stringify({name:s.name,description:'Designed teaching network · '+s.lesson,document:starterDocument(s)})});onProject(p.id)}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy('')}}
 return <section className="sr-page starter-collection"><p>Small designed networks with actual editable links, costs, capacity in Mb/s and traffic demands. Open a copy in Network Designer, select a source and destination and use Compare route before and after editing. These examples are not GNNet simulator records; learned performance predictions are unavailable.</p>{error&&<p className="inline-error" role="alert">{error}</p>}<div className="sr-topologies">{specs.map(s=><button key={s.name} className="sr-topology" disabled={!!busy} onClick={()=>void open(s)}><div className="sr-topology-title"><strong>{s.name}</strong><span>{s.points.length} routers</span></div><svg viewBox="0 0 360 200" width="100%" role="img" aria-label={s.name+' topology'} style={{background:'#f0f3e9'}}>{s.edges.map(([a,b],i)=><line key={i} x1={s.points[a][0]} y1={s.points[a][1]} x2={s.points[b][0]} y2={s.points[b][1]} stroke="#799780" strokeWidth="2"/>)}{s.points.map(([x,y],i)=><g key={i} transform={'translate('+x+' '+y+')'}><g transform="translate(-19 -15)"><DeviceGlyph size={38}/></g><text y="28" textAnchor="middle" fontSize="12" fill="#183A34" fontWeight="600">R{i+1}</text></g>)}</svg><div className="sr-topology-info"><span>{s.lesson}</span><b>{busy===s.name?'Creating project…':'Open practice network →'}</b></div></button>)}</div></section>
}
