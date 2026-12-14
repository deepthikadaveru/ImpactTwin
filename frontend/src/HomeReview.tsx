import { useId, useState } from 'react';
import { ArrowRight, ArrowUpRight, BookOpen, FolderOpen, Network, Plus, RotateCcw } from 'lucide-react';
import { DeviceGlyph } from './NetworkLayout';
import './home-review.css';

type Destination='learn'|'atlas'|'import'|'build';
const modes=['Baseline','Link failure','Higher cost'] as const;
type Mode=typeof modes[number];
const links=[{a:0,b:1,cost:10},{a:1,b:3,cost:10},{a:0,b:2,cost:15},{a:2,b:3,cost:20}];
const points=[[64,133],[252,55],[252,211],[440,133]];
const names=['Source','Router A','Router B','Destination'];
function Example({mode}:{mode:Mode}){
 const id=useId(), failure=mode==='Link failure', costs=links.map((l,i)=>i===0&&mode==='Higher cost'?30:l.cost);
 const upper=failure?Infinity:costs[0]+costs[1],lower=costs[2]+costs[3],useUpper=upper<=lower,best=Math.min(upper,lower);
 const activePath=useUpper?'M64 133L252 55L440 133':'M64 133L252 211L440 133';
 return <>
 <svg className="home-network" viewBox="0 0 504 274" role="img" aria-label={'Illustrative network; selected path via Router '+(useUpper?'A':'B')+', total cost '+best}>
 <defs><pattern id={id} width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r=".75" fill="#688B76" opacity=".38"/></pattern></defs>
 <rect width="504" height="274" fill={'url(#'+id+')'}/>
 {links.map((l,i)=>{const a=points[l.a],b=points[l.b],active=i<2?useUpper:!useUpper,down=i===1&&failure,changed=i===0&&mode==='Higher cost';return <g key={i}>
 <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={down?'#F49B85':active?'#B6DCB7':'#70917E'} strokeWidth={active?3.5:1.6} strokeDasharray={down?'6 5':undefined}/>
 <g transform={'translate('+((a[0]+b[0])/2)+' '+((a[1]+b[1])/2+(i<2?-13:15))+')'}><rect x={down?-22:-15} y="-12" width={down?44:30} height="23" rx="5" fill={changed||down?'#F49B85':'#194B3D'}/><text fill={changed||down?'#18352C':'#FAF7EF'} textAnchor="middle" y="4" fontSize="12" fontWeight="600">{down?'Down':costs[i]}</text></g>
 </g>})}
 <circle r="5" fill="#F49B85" className="home-motion"><animateMotion key={activePath} path={activePath} dur="3s" repeatCount="indefinite"/></circle>
 {points.map(([x,y],i)=><g key={i} transform={'translate('+x+' '+y+')'}><g transform="translate(-22 -18)"><DeviceGlyph kind={i===0||i===3?'endpoint':'router'} size={44}/></g><text y="35" fill="#FAF7EF" textAnchor="middle" fontSize="13" fontWeight="600">{names[i]}</text></g>)}
 </svg>
 <div className="home-result" aria-live="polite"><div><small>Selected route</small><strong>Via router {useUpper?'A':'B'}</strong></div><div><small>Total cost</small><strong className="home-cost">{best}{mode!=='Baseline'&&<span>+{best-20}</span>}</strong></div><div><small>Destination</small><strong>Reachable</strong></div></div>
 <p className="home-explanation">{mode==='Baseline'?'The upper route costs 20, compared with 35 via Router B.':failure?'The upper route is unavailable. The intact lower route costs 35.':'The upper route now costs 40. The lower route costs 35 and becomes preferred.'}</p>
 </>;
}
export default function HomeReview({open}:{open:(destination:Destination)=>void}){
 const [mode,setMode]=useState<Mode>('Baseline');
 return <div className="home-review">
 <section className="home-hero">
 <div className="home-intro"><div className="home-eyebrow"><span/> NETWORK INTELLIGENCE</div><h1>Understand networks.<br/>Predict the <em>impact.</em></h1><p>Explore real network configurations, estimate performance and evaluate the consequences of a change before deployment.</p><div className="home-actions"><button className="home-primary" onClick={()=>open('atlas')}>Explore networks <ArrowRight size={18}/></button><button className="home-secondary" onClick={()=>open('learn')}>Start learning <ArrowUpRight size={16}/></button></div><div className="home-proof"><span>Graph neural networks</span><span>Digital twin experiments</span></div></div>
 <div className="home-demo"><header><div><span className="home-demo-kicker">INTERACTIVE EXAMPLE</span><h2>One change. A different route.</h2></div><button aria-label="Reset example" title="Reset example" className="home-demo-reset" onClick={()=>setMode('Baseline')}><RotateCcw size={17}/></button></header><div className="home-mode" role="group" aria-label="Routing example scenario">{modes.map(m=><button key={m} aria-pressed={mode===m} onClick={()=>setMode(m)}>{m}</button>)}</div><Example mode={mode}/><footer><span><i/>Selected path</span><span><i/>Changed link / packet</span><span>Illustrative route calculation</span></footer></div>
 </section>
 <section className="home-work"><div className="home-work-head"><div><div className="home-eyebrow"><span/> YOUR WORKSPACE</div><h2>Start with a network.</h2></div><p>Choose a starting point, then analyze, predict and compare.</p></div><div className="home-entry-grid">{[{key:'learn',title:'Learn',detail:'Understand packets, routing and congestion.',icon:BookOpen},{key:'atlas',title:'Explore',detail:'Browse actual GNNet configurations.',icon:Network},{key:'import',title:'Import',detail:'Inspect an existing network file.',icon:FolderOpen},{key:'build',title:'Create',detail:'Design a network from scratch.',icon:Plus}].map(({key,title,detail,icon:Icon})=><button key={key} onClick={()=>open(key as Destination)}><Icon size={23} strokeWidth={1.7}/><div><h3>{title}</h3><p>{detail}</p></div><ArrowUpRight size={17} className="home-entry-arrow"/></button>)}</div></section>
 <div className="home-evidence"><span>Built with GNNet 2021</span><span>Four graph neural networks</span><span>Controlled FRRouting lab evidence</span></div>
 </div>
}
