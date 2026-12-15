import type { GnnetDocument } from './studioTypes';
import type { researchProposal } from './researchProposal';
import { compact, type VisualArc } from './VisualWorkspace';
const pct=(v:number|null|undefined)=>v==null?'Unknown':compact(v*100)+'%';
const sum=(d:GnnetDocument)=>d.flows.reduce((s,f)=>s+f.offered_rate,0);
const delta=(a:number,b:number,suffix='')=>a===b?'Unchanged':(b>a?'+':'−')+compact(Math.abs(b-a))+suffix;
function Meter({value}:{value:number|null|undefined}){if(value==null)return <span>Unknown</span>;return <div className={'pc-load-meter '+(value>1?'pc-danger':value>=.8?'pc-caution':'pc-good')}><div className="pc-load-number"><strong>{pct(value)}</strong><small>{value>1?'Over capacity':value===1?'At capacity':value>=.8?'Near capacity':'Spare capacity'}</small></div><div className="pc-load-track"><i style={{width:Math.min(100,value*100)+'%'}}/></div></div>}
export default function ResearchComparison({baseline,proposal,arcs,after,selected,forecastReady}:{baseline:GnnetDocument;proposal:ReturnType<typeof researchProposal>;arcs:VisualArc[];after:VisualArc[];selected:string;forecastReady:boolean}){
 const old=arcs.find(a=>JSON.stringify([a.source,a.target])===selected),next=after.find(a=>JSON.stringify([a.source,a.target])===selected);
 const oldPeak=arcs[0]?.load,newPeak=after.find(a=>!proposal.failedDirections.includes(JSON.stringify([a.source,a.target]))&&a.load!=null)?.load??0;
 const active=baseline.flows.filter(f=>f.offered_rate>0).length;
 const oldHot=arcs.filter(a=>(a.load??0)>=1).length,newHot=after.filter(a=>(a.load??0)>=1).length;
 const interruptedRate=proposal.interrupted.reduce((n,f)=>n+f.offered_rate,0),selectedOffline=proposal.failedDirections.includes(selected);
 const rows:{label:string;before:string;after:string;difference?:string;tone?:string;meter?:[number|null|undefined,number|null|undefined]}[]=[
 {label:'Selected direction capacity',before:old?compact(old.capacity):'—',after:next?compact(next.capacity):'—',difference:old&&next?delta(old.capacity,next.capacity):undefined},
 {label:'Selected direction offered load',before:pct(old?.load),after:selectedOffline?'Offline':pct(next?.load),meter:[old?.load,selectedOffline?null:next?.load],tone:selectedOffline?'danger':undefined,difference:selectedOffline?'Disabled':undefined},
 {label:'Total offered rate',before:compact(sum(baseline)),after:compact(sum(proposal.document)),difference:delta(sum(baseline),sum(proposal.document))},
 {label:'Active flows',before:String(active),after:String(proposal.active.length),difference:delta(active,proposal.active.length)},
 {label:'Peak offered load',before:pct(oldPeak),after:pct(newPeak),meter:[oldPeak,newPeak],difference:oldPeak!=null&&newPeak!=null?delta(oldPeak*100,newPeak*100,' pp'):'Unknown'},
 {label:'Directions at / above capacity',before:String(oldHot),after:String(newHot),difference:delta(oldHot,newHot),tone:newHot>oldHot?'caution':newHot<oldHot?'good':undefined},
 {label:'Intact archived routes',before:String(active),after:String(proposal.active.length-proposal.interrupted.length)},
 {label:'Interrupted archived routes',before:'0',after:String(proposal.interrupted.length),tone:proposal.interrupted.length?'danger':undefined},
 {label:'Rerouted active flows',before:'0',after:String(proposal.rerouted.length),tone:proposal.rerouted.length?'changed':undefined},{label:'Reachable active flows',before:String(active),after:String(proposal.active.length-proposal.blocked),difference:delta(active,proposal.active.length-proposal.blocked)},{label:'Offered rate on interrupted original paths',before:'0',after:compact(interruptedRate),tone:interruptedRate?'changed':undefined},{label:'Offered rate without route',before:'0',after:compact(proposal.blockedRate),tone:proposal.blockedRate?'danger':undefined},
 {label:'Active flows without surviving path',before:'0',after:String(proposal.blocked),tone:proposal.blocked?'danger':undefined},
 {label:'Queueing risk',before:(oldPeak??0)>1?'Excess demand':(oldPeak??0)>=1?'At capacity':'Demand fits',after:newPeak==null?'Unknown':newPeak>1?'Excess demand':newPeak>=1?'At capacity':'Demand fits',tone:newPeak==null?'changed':newPeak>1?'danger':newPeak>=1?'caution':'good'},
 {label:'Performance forecast',before:forecastReady?'Estimated':'Not requested',after:forecastReady?'Estimated':'Not available yet'}
 ];
 return <><div className="pc-main-table"><table><thead><tr><th>Metric</th><th>Before</th><th>After</th><th>Difference</th></tr></thead><tbody>{rows.map(r=>{const changed=r.before!==r.after;const v=r.meter?.[1],prev=r.meter?.[0];const tone=r.tone??(r.meter&&v!=null?(v>1?'danger':prev!=null&&v<prev?'good':v>=.8?'caution':'changed'):'changed');return <tr key={r.label}><th>{r.label}</th><td>{r.meter?<Meter value={prev}/>:r.before}</td><td className={changed?'pc-cell-'+tone:''}>{r.meter&&r.after!=='Offline'?<Meter value={v}/>:<b>{r.after}</b>}</td><td className={'pc-difference '+(changed?'pc-text-'+tone:'')}>{changed?r.difference??'Changed':'Unchanged'}</td></tr>})}</tbody></table></div><small className="rc-units">Rates use native GNNet units. Archived routing costs are not supplied. After failure, load assumes intact routes are preserved and interrupted routes repaired by minimum hop count. Actual reconvergence, delay and loss are not established.</small></>
}
