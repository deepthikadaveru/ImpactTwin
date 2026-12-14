from contextlib import asynccontextmanager
from datetime import datetime,timezone
import gzip
import json
from pathlib import Path
from fastapi import FastAPI,Depends,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from .config import settings
from .db import Base,engine,get_db
from .models import Campaign,Experiment
from .schemas import CampaignCreate, NetworkComparison
from .services.exact_network import compare_networks
from .services.campaigns import create_campaign,serialize_campaign,serialize_experiment,block_campaign
from .services.dataset import all_records,quality,export_csv
from .services.lab import LabAdapter
from .services.ml import status as model_status,train_baseline
from .services.prediction_support import lab_prediction_support
from .services.planner import Draft, baseline as planner_baseline, review as planner_review
from .services.studio import router as studio_router
from .services.dataset_explorer import router as dataset_explorer_router
from .services.research_progress import campaign_progress
from .services.topology import load_topology,graph_from_config,validate_topology
@asynccontextmanager
async def lifespan(app):
    Path(settings.data_dir).mkdir(parents=True,exist_ok=True);Path("models/checkpoints").mkdir(parents=True,exist_ok=True);Base.metadata.create_all(bind=engine);yield
app=FastAPI(title="ImpactTwin API",version="1.0.0",description="Automated network change-impact research platform",lifespan=lifespan)
app.include_router(studio_router)
app.include_router(dataset_explorer_router)
app.add_middleware(CORSMiddleware,allow_origins=settings.origins,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
@app.get("/api/health")
def health():return {"status":"ok","service":"ImpactTwin API","time":datetime.now(timezone.utc).isoformat()}
@app.get("/api/overview")
def overview(db:Session=Depends(get_db)):
    cs=db.query(Campaign).all();es=db.query(Experiment).all();lab=LabAdapter().status()
    return {"campaigns":len(cs),"running_campaigns":sum(c.status in ("running","queued","paused") for c in cs),"experiments":len(es),"valid_measured_records":quality(all_records(db))["valid_records"],"lab":lab,"model":model_status()}
@app.get("/api/lab/status")
def lab_status():return LabAdapter().status()
@app.get("/api/lab/cost-trials")
def lab_cost_trials():
    path = Path(settings.data_dir) / "processed" / "lab" / "cost-trials.json"
    if not path.is_file():
        return None
    return FileResponse(path, media_type="application/json")
@app.get("/api/lab/trials")
def lab_trials():
    journal = Path(settings.data_dir) / "processed" / "lab"
    reports = []
    for path in sorted(journal.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise HTTPException(503, "Local experiment journal could not be read.") from exc
        if isinstance(record, dict) and {"readiness", "trials", "probe", "restoration_pending"} <= record.keys():
            reports.append((path.stem, record, "local"))
    archive = Path(__file__).resolve().parents[2] / "docs" / "experiments" / "lab"
    local_names = {name for name, _, _ in reports}
    for name, receipt in (("cost-trials", "automated-cost-sham"), ("link-failure", "link-failure"),
                          ("traffic-trials", "traffic-trials")):
        path = archive / f"{receipt}.json.gz"
        if name not in local_names and path.is_file():
            with gzip.open(path, "rt", encoding="utf-8") as source:
                reports.append((name, json.load(source), "archive"))
    if not reports:
        return None
    reports.sort(key=lambda item: item[1]["started_at"])
    _, first, _ = reports[0]
    nodes = len(load_topology()["topology"]["nodes"])
    return {"source": first["source"], "destination": first["destination"], "target": first["target"],
            "prediction": lab_prediction_support(nodes),
            "restoration_pending": any(r["restoration_pending"] for _, r, origin in reports if origin == "local"),
            "trials": [trial | {"run_id": name, "started_at": r["started_at"], "origin": origin}
                       for name, r, origin in reports for trial in r["trials"]]}


@app.get("/api/planner/network")
def planning_network():
    try:
        return planner_baseline()
    except (ValueError, OSError) as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/planner/review")
def planning_review(draft: Draft):
    try:
        return planner_review(draft)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/research/gnnet-comparison")
def gnnet_comparison_progress():
    return campaign_progress(settings.data_dir, settings.gnnet_comparison_run_dir)


@app.get("/api/research/progress")
def research_progress():
    root = Path(settings.data_dir) / "processed"
    results = []
    for run, label in (("quality-460bbdf", "GraphSAGE delay and variance"),
                       ("variance-chebnet-20261213", "ChebNet variance")):
        path = root / run / "summary.json"
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            row = {key: saved[key] for key in ("status", "unique_paths", "unique_scenarios")}
            row["recorded_at"] = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
        except (OSError, ValueError, KeyError):
            continue
        results.append(row | {"candidate": label})
    return results
@app.get("/api/topology")
def topology():
    cfg=load_topology();g=graph_from_config(cfg)
    return {"name":cfg.get("name","ImpactTwin lab"),"nodes":[{"id":n,**a} for n,a in g.nodes(data=True)],"links":[{"source":a,"target":b,**d} for a,b,d in g.edges(data=True)],"validation_errors":validate_topology(cfg),"source":"lab/topology.clab.yml"}
@app.post("/api/network/compare")
def network_compare(payload: NetworkComparison):
    try:
        return compare_networks(payload.baseline, payload.proposed)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/campaigns")
def campaigns(db:Session=Depends(get_db)):return [serialize_campaign(c) for c in db.query(Campaign).order_by(Campaign.created_at.desc()).limit(100).all()]
@app.post("/api/campaigns",status_code=201)
def new_campaign(payload:CampaignCreate,db:Session=Depends(get_db)):
    try:return serialize_campaign(create_campaign(db,payload))
    except ValueError as e:raise HTTPException(422,str(e))
@app.post("/api/campaigns/{cid}/start")
def start(cid:str,db:Session=Depends(get_db)):
    c=db.get(Campaign,cid)
    if not c:raise HTTPException(404,"Campaign not found.")
    if c.status not in ("queued","blocked"):raise HTTPException(409,f"Cannot start from {c.status}.")
    return serialize_campaign(block_campaign(db,c))
@app.post("/api/campaigns/{cid}/{action}")
def control(cid:str,action:str,db:Session=Depends(get_db)):
    if not db.get(Campaign,cid):raise HTTPException(404,"Campaign not found.")
    raise HTTPException(409,"Controls activate only after the verified lab runner is configured. No mutation was performed.")
@app.get("/api/experiments")
def experiments(campaign_id:str|None=None,limit:int=100,db:Session=Depends(get_db)):
    q=db.query(Experiment)
    if campaign_id:q=q.filter(Experiment.campaign_id==campaign_id)
    return [serialize_experiment(e) for e in q.order_by(Experiment.created_at.desc()).limit(min(max(limit,1),500)).all()]
@app.get("/api/dataset/quality")
def dataset_quality(db:Session=Depends(get_db)):return quality(all_records(db))
@app.get("/api/dataset/export.csv")
def dataset_export(db:Session=Depends(get_db)):
    p=Path(settings.data_dir)/"exports"/"impacttwin_experiments.csv";export_csv(all_records(db),p);return FileResponse(p,media_type="text/csv",filename="impacttwin_experiments.csv")
@app.get("/api/models/status")
def models_status():return model_status()
@app.post("/api/models/train-baseline")
def train(db:Session=Depends(get_db)):
    try:return train_baseline(all_records(db))
    except ValueError as e:raise HTTPException(422,str(e))
@app.get("/api/reports/summary")
def report(db:Session=Depends(get_db)):return {"generated_at":datetime.now(timezone.utc).isoformat(),"campaigns":[serialize_campaign(c) for c in db.query(Campaign).all()],"experiment_count":db.query(Experiment).count(),"dataset_quality":quality(all_records(db)),"research_note":"Only validated measured_lab records are ground truth."}
