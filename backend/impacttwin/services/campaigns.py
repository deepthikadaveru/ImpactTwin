import json,random,uuid
from sqlalchemy.orm import Session
from ..models import Campaign,Experiment
from ..schemas import CampaignCreate
from .topology import load_topology,validate_topology
def make_id(p):return f"{p}_{uuid.uuid4().hex[:10]}"
def scenario_plan(c):
    cfg=load_topology(); errors=validate_topology(cfg)
    if errors:raise ValueError("; ".join(errors))
    links=[l.get("vars",{}).get("link_id",f"link-{i+1}") for i,l in enumerate(cfg["topology"]["links"])]
    rng=random.Random(c.seed);out=[]
    for rep in range(c.repetitions):
        for action in c.change_types:
            for link in links:
                if len(out)>=c.max_attempts:return out
                out.append({"scenario_id":f"S{len(out)+1:04d}","repetition":rep+1,"action":action,"target_link":link,"topology_id":"impacttwin-five-router","traffic_profile":c.traffic_profile,"proposed_ospf_cost":rng.choice([5,10,20,40,80]) if action=="ospf_cost_change" else None})
    rng.shuffle(out);return out
def create_campaign(db:Session,payload:CampaignCreate):
    rows=scenario_plan(payload);c=Campaign(id=make_id("CMP"),name=payload.name,status="queued",config_json=payload.model_dump_json(),total_scenarios=len(rows),message="Plan created; live mutation is safety-blocked until recovery checks are verified.")
    db.add(c);db.commit();db.refresh(c);return c
def serialize_campaign(c):return {"id":c.id,"name":c.name,"status":c.status,"total_scenarios":c.total_scenarios,"completed":c.completed,"failed":c.failed,"valid_records":c.valid_records,"message":c.message,"config_json":c.config_json,"created_at":c.created_at.isoformat() if c.created_at else None}
def serialize_experiment(e):
    try:r=json.loads(e.record_json)
    except Exception:r={}
    return {"id":e.id,"campaign_id":e.campaign_id,"status":e.status,"action":e.action,"target_link":e.target_link,"record":r,"created_at":e.created_at.isoformat() if e.created_at else None}
def block_campaign(db,c):
    scenarios=scenario_plan(CampaignCreate.model_validate_json(c.config_json));c.status="blocked";c.message="No network mutation performed. Configure and verify interface mapping, baseline capture, recovery and post-restore checks first."
    for s in scenarios:
        r={"scenario":s,"data_origin":"planned_scenario","prediction":None,"baseline":None,"observed":None,"observed_delta":None,"restoration":{"attempted":False,"verified":False},"notes":"Plan only; not a measurement. Mutation blocked by safety guard."}
        db.add(Experiment(id=make_id("EXP"),campaign_id=c.id,status="blocked",action=s["action"],target_link=s["target_link"],record_json=json.dumps(r)))
    c.completed=len(scenarios);c.failed=len(scenarios);db.commit();return c
