import './research-review.css';
import CampaignProgress from './CampaignProgress';
import { useState } from 'react';

const root='https://github.com/deepthikadaveru/ImpactTwin';
const evidence=root+'/blob/cb7963a210e48407770b68f75b2599de26285c94/';
const models=[
 ['GraphSAGE','Learns by combining information from neighboring routers.','Neighborhood aggregation'],
 ['ChebNet','Uses spectral graph filters to capture relationships across multiple hops.','Spectral convolution'],
 ['ResGatedGCN','Learns which neighboring messages matter using gates and residual connections.','Gated message passing'],
 ['GraphTransformer','Uses graph-masked attention to weigh relevant neighboring routers.','Graph attention'],
];
export default function ResearchReview(){
 const [showProgress,setShowProgress]=useState(false);
 return <article className="rr-report rr-paper about-impact">
 <header className="rr-paper-title"><small>ABOUT IMPACTTWIN</small><h1>Understand networks.<br/>Predict the impact of change.</h1><p>Network Change Impact Prediction Using a Digital Twin and Graph Neural Networks</p></header>
 <section className="rr-paper-section"><h2>What is ImpactTwin?</h2><p>ImpactTwin helps users explore network configurations, forecast performance and evaluate hypothetical changes before deployment. It combines graph analysis, machine learning and controlled virtual network experiments to support informed network decisions.</p></section>
 <section className="rr-paper-section"><h2>How it works</h2><div className="rr-flow">{[['Configure','Topology, routes, capacity and traffic'],['Predict','Graph features and learned path performance'],['Compare','Baseline and hypothetical changes'],['Verify','Simulator evidence or controlled lab measurements']].map(([title,detail],i)=><div className="rr-flow-step" key={title}><h3>{title}</h3><p>{detail}</p>{i<3&&<span className="rr-flow-arrow" aria-hidden="true">→</span>}</div>)}</div><p className="rr-paper-note">React · TypeScript · FastAPI · PyTorch · NetworkX · SQLite · DuckDB / Parquet · Containerlab · FRRouting</p></section>
 <section className="rr-paper-section"><h2>Built on graph learning</h2><p>Networks are naturally graphs. Our four models learn from 18 configuration-only features to estimate mean packet delay, delay variance and packet loss.</p><div className="rr-paper-models">{models.map(([name,detail,method])=><div key={name}><small>{method}</small><h3>{name}</h3><p>{detail}</p></div>)}</div></section>
 <section className="rr-paper-section"><h2>Data and development results</h2><p>Models were trained using the GNNet 2021 simulator dataset, with a matched two-seed comparison across four architectures.</p><div className="rr-stat-grid">{[['173M','Training-population paths audited'],['46.368M','Training presentations'],['25–50','Routers in training domain'],['4','GNN architectures']].map(([value,label])=><div key={label} className="rr-stat"><strong>{value}</strong><b>{label}</b></div>)}</div><p className="rr-paper-note">Training presentations include repeated exposures across models and seeds; they are not unique paths.</p><div className="rr-table"><table><thead><tr><th>Prediction target</th><th>Leading development candidate</th><th>MAE ↓</th></tr></thead><tbody><tr><td>Mean delay</td><td>ResGatedGCN</td><td>0.018057</td></tr><tr><td>Delay variance</td><td>GraphTransformer</td><td>0.003905</td></tr><tr><td>Packet loss</td><td>Configured-load baseline</td><td>0.000332</td></tr></tbody></table></div><p className="rr-paper-note">Matched development selection results, not independent test accuracy. Delay and variance use native simulator units and squared units; loss uses a fraction. Capacity-change accuracy, uncertainty calibration and larger-network transfer remain unqualified.</p></section>
 <section className="rr-paper-section"><h2>The project</h2><p>Final-year B.Tech project · Department of Computer Science and Engineering<br/>Mahatma Gandhi Institute of Technology, Hyderabad</p><div className="rr-links"><a href={root} target="_blank" rel="noreferrer">Source code ↗</a><a href={evidence+'docs/experiments/gnnet-campaign/model-readiness-20261213.md'} target="_blank" rel="noreferrer">Research results ↗</a><a href={evidence+'docs/PRETRAINING_AUDIT.md'} target="_blank" rel="noreferrer">Technical audit ↗</a><a href={evidence+'docs/experiments/lab/intervention-matrix.md'} target="_blank" rel="noreferrer">Digital twin experiments ↗</a><a href="https://bnn.upc.edu/challenge/gnnet2021/dataset/" target="_blank" rel="noreferrer">GNNet dataset ↗</a></div></section>
 <details className="rr-paper-section" onToggle={event=>setShowProgress(event.currentTarget.open)}><summary>Local checkpoint progress</summary>{showProgress&&<CampaignProgress/>}</details>
 <footer className="rr-footer">ImpactTwin · Research and development project · December 2026</footer>
 </article>
}
