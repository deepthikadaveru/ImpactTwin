from pathlib import Path
import json,joblib,numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score
from sklearn.model_selection import GroupShuffleSplit
def status():
    p=Path("models/checkpoints")
    files=[x.name for x in p.glob("*.joblib") if x.is_file()] if p.exists() else []
    gnn_files=[x.name for x in p.glob("*.pt") if x.is_file()] if p.exists() else []
    return {"baseline_model_available":bool(files),"model_artifacts":files,"gnn_artifacts":gnn_files,"gnn_models":{"GraphSAGE":"implemented; train before use","ChebNet":"implemented; train before use","ResGatedGCN":"implemented; train before use","GraphTransformer":"implemented; train before use"},"message":"Architectures are implemented. No real-network accuracy is claimed until training/evaluation on provenance-tagged data is completed."}
def train_baseline(records):
    X=[];y=[];groups=[]
    for r in records:
        if r.get("data_origin")!="measured_lab" or r.get("experiment_status") not in ("completed","valid"):continue
        s=r.get("scenario") or {};b=r.get("baseline") or {};o=r.get("observed") or {}
        if b.get("rtt_ms") is None or o.get("rtt_ms") is None:continue
        code={"link_failure":0,"link_restore":1,"ospf_cost_change":2}.get(s.get("action"),-1)
        if code<0:continue
        X.append([float(b["rtt_ms"]),float(b.get("packet_loss_rate") or 0),code,float(s.get("proposed_ospf_cost") or 10)]);y.append(float(o["rtt_ms"])-float(b["rtt_ms"]));groups.append(str(s.get("topology_id") or "unknown"))
    if len(X)<10:raise ValueError(f"Need at least 10 valid measured RTT records; found {len(X)}.")
    if len(set(groups))<2:raise ValueError("Need at least two topology/scenario groups for group-aware evaluation.")
    X=np.asarray(X);y=np.asarray(y);groups=np.asarray(groups);tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=42).split(X,y,groups))
    m=RandomForestRegressor(n_estimators=200,min_samples_leaf=2,random_state=42,n_jobs=-1).fit(X[tr],y[tr]);pred=m.predict(X[te])
    result={"model":"RandomForestRegressor baseline","target":"delta_rtt_ms","records":len(X),"train_records":len(tr),"test_records":len(te),"groups":len(set(groups)),"mae":float(mean_absolute_error(y[te],pred)),"rmse":float(np.sqrt(mean_squared_error(y[te],pred))),"r2":float(r2_score(y[te],pred)) if len(te)>1 else None,"data_origin":"measured_lab","warning":"One group split is not enough for scientific generalization claims."}
    p=Path("models/checkpoints/rf_baseline.joblib");p.parent.mkdir(parents=True,exist_ok=True);joblib.dump({"model":m,"evaluation":result},p);p.with_suffix(".metrics.json").write_text(json.dumps(result,indent=2),encoding="utf-8");return result
