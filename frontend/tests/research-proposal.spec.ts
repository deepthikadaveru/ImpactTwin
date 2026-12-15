import { test, expect } from '@playwright/test';
import { researchProposal, emptyResearchEdits, directionKey } from '../src/researchProposal';
import { directedLoads } from '../src/GuidedStudio';
import type { GnnetDocument } from '../src/studioTypes';

const arc={bandwidth:10,port:null,attributes:{}};
const d:GnnetDocument={format:'impacttwin.gnnet.v1',routing:'explicit',provenance:{dataset:'test',partition:'train',archive:'test',scenario:'test',row:0,graph:'test',routing:'test',workload_intensity:1,configuration_sha256:'test'},nodes:['0','1','2','3'].map(id=>({id,name:id,kind:'router',x:0,y:0,attributes:{}})),links:[['0','1'],['1','3'],['0','2'],['2','3']].map(([source,target],i)=>({id:String(i),source,target,forward:{...arc},reverse:{...arc}})),flows:[{route:['0','1','3'],offered_rate:6,packet_size:1000,workload:'test'},{route:['3','1','0'],offered_rate:2,packet_size:1000,workload:'test'},{route:['2','3'],offered_rate:7,packet_size:1000,workload:'test'}]};
const k=directionKey;
test('one-way failure reroutes affected flows and preserves reverse traffic',()=>{
 const p=researchProposal(d,{...emptyResearchEdits,failed:[k('0','1')]});
 expect(p.rerouted).toHaveLength(1);
 expect(p.flowResults[0].route).toEqual(['0','2','3']);
 expect(p.flowResults[1].route).toEqual(['3','1','0']);
 const a=directedLoads(p.routedDocument);
 expect(a.find(x=>x.source==='0'&&x.target==='1')?.demand).toBe(0);
 expect(a.find(x=>x.source==='1'&&x.target==='0')?.demand).toBe(2);
 expect(a.find(x=>x.source==='2'&&x.target==='3')?.load).toBeCloseTo(1.3);
 expect(d.flows[0].route).toEqual(['0','1','3']);
});
test('combined capacity traffic and failures recalculate load',()=>{
 const p=researchProposal(d,{...emptyResearchEdits,failed:[k('0','1')],rates:{[k('0','3')]:8},capacities:{[k('2','3')]:5}});
 const a=directedLoads(p.routedDocument).find(x=>x.source==='2'&&x.target==='3')!;
 expect(a.demand).toBe(15);expect(a.capacity).toBe(5);expect(a.load).toBe(3);
});
test('disconnected flows are excluded from routed load and counted as blocked demand',()=>{
 const p=researchProposal(d,{...emptyResearchEdits,failed:[k('0','1'),k('0','2')]});
 expect(p.blocked).toBe(1);expect(p.blockedRate).toBe(6);expect(p.flowResults[0].route).toBeNull();
 expect(p.routedDocument.flows).toHaveLength(2);
});
test('router failure cannot route traffic through or to the disabled router',()=>{
 const p=researchProposal(d,{...emptyResearchEdits,routers:['3']});
 expect(p.blocked).toBe(3);expect(p.blockedRate).toBe(15);expect(p.routedDocument.flows).toHaveLength(0);
});
