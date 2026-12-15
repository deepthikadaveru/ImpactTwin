import { useState } from 'react';
import { api } from './api';
import type { StudioDocument } from './studioTypes';
type Outcome={source:string;target:string;generated:number;delivered:number;dropped:number;delay_ms:number|null;delay_variance_ms2:number|null;drop_fraction:number|null};
type Twin={baseline:Outcome[];proposed:Outcome[];assumptions:{duration_seconds:number;queue_waiting_packets:number;per_hop_propagation_ms:number}};
const fmt=(v:number|null|undefined)=>v==null?'—':Number(v.toPrecision(5)).toLocaleString();
export default function PacketTwin({baseline,proposed}:{baseline:StudioDocument;proposed:StudioDocument}){
 const [duration,setDuration]=useState(1),[buffer,setBuffer]=useState(32),[propagation,setPropagation]=useState(1),[busy,setBusy]=useState(false),[error,setError]=useState(''),[result,setResult]=useState<Twin>();
 const [fingerprint,setFingerprint]=useState('');
 const key=JSON.stringify({baseline,proposed,duration,buffer,propagation});
 const current=result&&fingerprint===key?result:undefined;
 async function run(){setBusy(true);setError('');setResult(undefined);try{const r=await api<Twin>('/api/studio/projects/tools/packet-twin',{method:'POST',body:JSON.stringify({baseline,proposed,duration_seconds:duration,buffer_packets:buffer,propagation_ms:propagation})});setResult(r);setFingerprint(key)}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
 const total=(rows:Outcome[],k:'generated'|'delivered'|'dropped')=>rows.reduce((s,r)=>s+r[k],0);
 const matched=current?current.baseline.filter(a=>current.proposed.some(b=>a.source===b.source&&a.target===b.target)):[];
 const paired=matched.map(a=>({a,b:current!.proposed.find(b=>a.source===b.source&&a.target===b.target)!}));
 const mean=(side:'a'|'b',field:'delay_ms'|'delay_variance_ms2'|'drop_fraction')=>{const valid=paired.filter(p=>p.a[field]!=null&&p.b[field]!=null);return valid.length?valid.reduce((s,p)=>s+p[side][field]!,0)/valid.length:null};
 return <section className="pc-report"><div className="pc-report-head"><h2>Virtual packet twin</h2><span>Independent synthetic simulation</span></div><p>Run both configurations with identical FIFO queue and propagation assumptions. This is not live hardware or GNNet simulator evidence.</p>
 <div className="rc-twin-controls"><label>Traffic duration (seconds)<input type="number" min={.1} max={10} step={.1} value={duration} disabled={busy} onChange={e=>setDuration(Number(e.target.value))}/></label><label>Waiting buffer (packets)<input type="number" min={0} max={1024} value={buffer} disabled={busy} onChange={e=>setBuffer(Number(e.target.value))}/></label><label>Per-hop propagation (ms)<input type="number" min={0} max={1000} step={.1} value={propagation} disabled={busy} onChange={e=>setPropagation(Number(e.target.value))}/></label><button className="action" disabled={busy||duration<=0||duration>10||buffer<0||buffer>1024||propagation<0||propagation>1000} onClick={()=>void run()}>{busy?'Simulating…':'Run before & after'}</button></div>
 {error&&<p role="alert">{error}</p>}{result&&!current&&<p>Configuration changed. Run again for the current proposal.</p>}
 {current&&<><div className="pc-main-table"><table><thead><tr><th>Metric</th><th>Before</th><th>After</th><th>Difference</th></tr></thead><tbody>{([
 ['Generated packets',total(current.baseline,'generated'),total(current.proposed,'generated')],
 ['Delivered packets',total(current.baseline,'delivered'),total(current.proposed,'delivered')],
 ['Dropped packets',total(current.baseline,'dropped'),total(current.proposed,'dropped')],
 ['Matched-flow mean delay (ms)',mean('a','delay_ms'),mean('b','delay_ms')],
 ['Matched-flow delay variance (ms²)',mean('a','delay_variance_ms2'),mean('b','delay_variance_ms2')],
 ['Matched-flow mean loss (%)',mean('a','drop_fraction')==null?null:mean('a','drop_fraction')!*100,mean('b','drop_fraction')==null?null:mean('b','drop_fraction')!*100]
 ] as [string,number|null,number|null][]).map(([label,a,b])=><tr key={label}><th>{label}</th><td>{fmt(a)}</td><td className={a!==b?'pc-cell-changed':''}>{fmt(b)}</td><td>{a!=null&&b!=null?fmt(b-a):'—'}</td></tr>)}</tbody></table></div><small>{paired.length} common flow pairs. Delay excludes undelivered packets; each metric uses pairs with both values. UDP only; round-robin equal-cost paths; all generated packets drained.</small><details><summary>Individual flow outcomes</summary><div className="pc-main-table"><table><thead><tr><th>Flow</th><th>Delay ms</th><th>Delivered</th><th>Dropped</th></tr></thead><tbody>{paired.map(({a,b})=><tr key={a.source+':'+a.target}><th>{a.source} → {a.target}</th><td>{fmt(a.delay_ms)} → {fmt(b.delay_ms)}</td><td>{a.delivered} → {b.delivered}</td><td>{a.dropped} → {b.dropped}</td></tr>)}</tbody></table></div></details></>}
 </section>
}
