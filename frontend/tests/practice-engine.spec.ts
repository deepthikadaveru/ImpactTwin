import { test, expect } from '@playwright/test';
import { calculatePractice, editLink, arcKey, tick, emptyQueue, MAX_DISPLAYED_ROUTES, type Practice } from '../src/practiceEngine';
import type { StudioDocument } from '../src/studioTypes';

const doc:StudioDocument={format:'impacttwin.network.v1',nodes:[1,2,3,4].map(i=>({id:'r'+i,name:'R'+i,kind:'router',x:i*100,y:0})),links:[[1,2,10,10],[2,4,10,10],[1,3,15,10],[3,4,20,10]].map(([a,b,cost,capacity],i)=>({id:'l'+(i+1),source:'r'+a,target:'r'+b,source_port:'eth'+i,target_port:'eth'+i,cost,reverse_cost:cost,capacity_mbps:capacity,reverse_capacity_mbps:capacity,source_ip:null,target_ip:null})),demands:[{source:'r1',target:'r4',mbps:6,packet_bytes:1200,protocol:'UDP'}]};
const state=(document=doc):Practice=>({document,downLinks:[],downRouters:[]});
const direction=(p:Practice,id:string,reverse=false)=>calculatePractice(p).links.find(a=>a.id===arcKey(id,reverse))!;
test('capacity changes preserve cost and demand and recalculate directional load',()=>{
 const p=state(editLink(doc,'l1',{capacity_mbps:3,reverse_capacity_mbps:3}));
 expect(direction(state(),'l1').load).toBeCloseTo(.6);
 expect(direction(p,'l1').demand).toBe(6);
 expect(direction(p,'l1').load).toBe(2);
 expect(direction(p,'l1',true).load).toBe(0);
 expect(calculatePractice(p).paths('r1','r4')[0].cost).toBe(20);
 expect(doc.links[0].capacity_mbps).toBe(10);
});
test('traffic rates sum on shared links and use separate directional capacities',()=>{
 const p=state({...doc,demands:[...doc.demands,{source:'r2',target:'r4',mbps:7,packet_bytes:1200,protocol:'UDP'},{source:'r4',target:'r1',mbps:2,packet_bytes:1200,protocol:'UDP'}]});
 expect(direction(p,'l2').demand).toBe(13);
 expect(direction(p,'l2').load).toBeCloseTo(1.3);
 expect(direction(p,'l2',true).demand).toBe(2);
 expect(direction(p,'l2',true).load).toBeCloseTo(.2);
 expect(direction(p,'l1').demand).toBe(6);
});
test('cost change shifts traffic and equal paths split offered demand',()=>{
 const p=state(editLink(doc,'l1',{cost:25}));
 expect(calculatePractice(p).paths('r1','r4')).toHaveLength(2);
 expect(direction(p,'l1').demand).toBe(3);
 expect(direction(p,'l3').demand).toBe(3);
 const changed=state(editLink(doc,'l1',{cost:30}));
 expect(direction(changed,'l1').demand).toBe(0);
 expect(direction(changed,'l3').demand).toBe(6);
});
test('failure recalculates routed loads and disconnected demand',()=>{
 const p={...state(),downLinks:['l1']};
 expect(direction(p,'l3').demand).toBe(6);
 expect(calculatePractice({...p,downLinks:['l1','l3']}).reachable).toBe(0);
});
test('queue conserves packets across steps',()=>{
 let q=emptyQueue;
 for(let i=0;i<12;i++){q=tick(q,7,4,8);expect(q.offered).toBe(q.delivered+q.waiting+q.dropped)}
 expect(q.waiting).toBe(8);expect(q.dropped).toBe(28);
});

test('bounds dense ECMP previews while accounting for all equal-cost paths', () => {
 const layers = [['source'], ...Array.from({length: 18}, (_, i) => [`left${i}`, `right${i}`]), ['target']];
 const nodes = layers.flat().map(id => ({id, name: id, kind: 'router' as const, x: 0, y: 0}));
 const links = layers.slice(1).flatMap((layer, i) => layers[i].flatMap(source => layer.map(target => ({
  ...doc.links[0], id: `${source}-${target}`, source, target, cost: 1, reverse_cost: null,
  reverse_capacity_mbps: null, capacity_mbps: 10,
 }))));
 const result = calculatePractice(state({...doc, nodes, links,
  demands: [{...doc.demands[0], source: 'source', target: 'target', mbps: 8}]}));
 const route = result.route('source', 'target');
 expect(route.count).toBe(2n ** 18n);
 expect(route.paths).toHaveLength(MAX_DISPLAYED_ROUTES);
 expect(result.links.find(link => link.id === 'source-left0:f')?.demand).toBe(4);
 expect(result.links.find(link => link.id === 'left0-right1:f')?.demand).toBe(2);
 expect(result.links.find(link => link.id === 'left17-target:f')?.demand).toBe(4);
});
