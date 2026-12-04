import csv,json
from pathlib import Path
from sqlalchemy.orm import Session
from ..models import Experiment
def all_records(db:Session):
    out=[]
    for e in db.query(Experiment).order_by(Experiment.created_at.desc()).all():
        try:r=json.loads(e.record_json)
        except Exception:continue
        r.update(experiment_id=e.id,campaign_id=e.campaign_id,experiment_status=e.status);out.append(r)
    return out
def quality(records):
    issues=[];measured=valid=0
    for i,r in enumerate(records):
        missing=[k for k in ("scenario","data_origin","baseline","observed","observed_delta") if k not in r]
        if missing:issues.append({"index":i,"severity":"error","message":f"Missing fields: {missing}"});continue
        if r["data_origin"]!="measured_lab":continue
        measured+=1;b=r.get("baseline") or {};o=r.get("observed") or {}
        if not any(b.get(k) is not None for k in ("rtt_ms","packet_loss_rate")) or not any(o.get(k) is not None for k in ("rtt_ms","packet_loss_rate")):
            issues.append({"index":i,"severity":"error","message":"Baseline or observed snapshot has no measured metric."});continue
        valid+=1
    return {"total":len(records),"measured_records":measured,"valid_records":valid,"issues":issues}
def export_csv(records,path:Path):
    cols=["experiment_id","campaign_id","experiment_status","data_origin","scenario_id","action","target_link","topology_id","baseline_rtt_ms","observed_rtt_ms","delta_rtt_ms","baseline_packet_loss_rate","observed_packet_loss_rate","delta_packet_loss_rate","restoration_verified"]
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
        for r in records:
            s=r.get("scenario") or {};b=r.get("baseline") or {};o=r.get("observed") or {};d=r.get("observed_delta") or {};restore=r.get("restoration") or {}
            w.writerow({"experiment_id":r.get("experiment_id"),"campaign_id":r.get("campaign_id"),"experiment_status":r.get("experiment_status"),"data_origin":r.get("data_origin"),"scenario_id":s.get("scenario_id"),"action":s.get("action"),"target_link":s.get("target_link"),"topology_id":s.get("topology_id"),"baseline_rtt_ms":b.get("rtt_ms"),"observed_rtt_ms":o.get("rtt_ms"),"delta_rtt_ms":d.get("rtt_ms"),"baseline_packet_loss_rate":b.get("packet_loss_rate"),"observed_packet_loss_rate":o.get("packet_loss_rate"),"delta_packet_loss_rate":d.get("packet_loss_rate"),"restoration_verified":restore.get("verified")})
