"""Reproducible four-model comparison for graph-level regression datasets."""
from __future__ import annotations
import json, random
from pathlib import Path
import numpy as np
import torch
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from .models import MODEL_REGISTRY, build_model


def load_jsonl(path):
    records=[]
    for line_no,line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(),1):
        if not line.strip(): continue
        r=json.loads(line)
        for key in ('x','edge_index','target','topology_id'):
            if key not in r: raise ValueError(f'{path}:{line_no} missing {key}')
        x=np.asarray(r['x'],dtype=np.float32); edges=np.asarray(r['edge_index'],dtype=np.int64)
        if x.ndim!=2 or not len(x): raise ValueError(f'{path}:{line_no} x must be a non-empty [nodes, features] matrix')
        if edges.size==0: edges=np.empty((2,0),dtype=np.int64)
        if edges.ndim!=2 or edges.shape[0]!=2: raise ValueError(f'{path}:{line_no} edge_index must have shape [2, edges]')
        if edges.size and (edges.min()<0 or edges.max()>=len(x)): raise ValueError(f'{path}:{line_no} edge index outside node range')
        if not np.isfinite(x).all() or not np.isfinite(float(r['target'])): raise ValueError(f'{path}:{line_no} contains non-finite values')
        records.append({'x':x,'edge_index':edges,'target':float(r['target']),'topology_id':str(r['topology_id']),'sample_id':str(r.get('sample_id',line_no))})
    if len(records)<4: raise ValueError('Need at least four graph records for train/test evaluation.')
    return records


def compare_models(records, out_dir='models/checkpoints', epochs=60, seed=42, hidden=64, lr=1e-3):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    if len({r['topology_id'] for r in records})<2: raise ValueError('Need at least two distinct topology_id groups to avoid node/scenario leakage.')
    dims={r['x'].shape[1] for r in records}
    if len(dims)!=1: raise ValueError('All graphs must have the same number of node features.')
    # Keep caller-owned records unchanged; normalize a private copy exactly once.
    X=np.concatenate([r['x'] for r in records],axis=0); mu=X.mean(0); sigma=X.std(0); sigma[sigma<1e-8]=1
    records=[{**r, 'x': ((r['x']-mu)/sigma).astype(np.float32, copy=False)} for r in records]
    groups=np.array([r['topology_id'] for r in records]); indices=np.arange(len(records))
    split=GroupShuffleSplit(n_splits=1,test_size=.25,random_state=seed)
    tr,te=next(split.split(indices,groups=groups)); device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    out=Path(out_dir); out.mkdir(parents=True,exist_ok=True); reports=[]
    for name in MODEL_REGISTRY:
        torch.manual_seed(seed); model=build_model(name,dims.pop() if False else records[0]['x'].shape[1],hidden).to(device)
        optimizer=torch.optim.AdamW(model.parameters(),lr=lr,weight_decay=1e-4); best=float('inf'); best_state=None; patience=12; stale=0
        # A group-aware test set remains untouched; early stopping uses a split of training records only.
        inner_groups=groups[tr]
        if len(set(inner_groups))>1:
            a,b=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=seed).split(tr,groups=inner_groups)); fit_idx=tr[a]; val_idx=tr[b]
        else: fit_idx=tr; val_idx=tr
        for epoch in range(epochs):
            model.train(); fit_order=fit_idx.copy(); np.random.shuffle(fit_order)
            for idx in fit_order:
                r=records[int(idx)]; x=torch.tensor(r['x'],device=device); e=torch.tensor(r['edge_index'],device=device); y=torch.tensor(r['target'],device=device,dtype=torch.float32)
                optimizer.zero_grad(); pred=model(x,e); loss=(pred-y).square(); loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(),2.0); optimizer.step()
            model.eval(); vals=[]
            with torch.no_grad():
                for idx in val_idx:
                    r=records[int(idx)]; vals.append((float(model(torch.tensor(r['x'],device=device),torch.tensor(r['edge_index'],device=device)).cpu())-r['target'])**2)
            v=float(np.mean(vals))
            if v<best-1e-8: best=v; best_state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}; stale=0
            else: stale+=1
            if stale>=patience: break
        if best_state: model.load_state_dict(best_state)
        model.eval(); truth=[]; pred=[]
        with torch.no_grad():
            for idx in te:
                r=records[int(idx)]; truth.append(r['target']); pred.append(float(model(torch.tensor(r['x'],device=device),torch.tensor(r['edge_index'],device=device)).cpu()))
        mae=float(mean_absolute_error(truth,pred)); rmse=float(np.sqrt(mean_squared_error(truth,pred))); r2=float(r2_score(truth,pred)) if len(truth)>1 else None
        report={'model':name,'target':'graph_level_regression_target','records':len(records),'train_records':len(tr),'test_records':len(te),'topology_groups':len(set(groups)),'epochs_run':epoch+1,'mae':mae,'rmse':rmse,'r2':r2,'device':str(device),'split':'GroupShuffleSplit by topology_id','seed':seed,'warning':'Scores are valid only for the dataset target/units and split used; use repeated topology-held-out runs before making broad generalization claims.'}
        torch.save({'model_name':name,'state_dict':model.state_dict(),'input_dim':records[0]['x'].shape[1],'hidden':hidden,'feature_mean':mu.tolist(),'feature_std':sigma.tolist(),'evaluation':report},out/f'{name.lower()}_best.pt')
        (out/f'{name.lower()}_metrics.json').write_text(json.dumps(report,indent=2),encoding='utf-8'); reports.append(report)
    (out/'model_comparison.json').write_text(json.dumps({'models':reports,'selection_rule':'Choose by held-out MAE/RMSE and calibration; do not select using training score.','data_count':len(records)},indent=2),encoding='utf-8')
    return sorted(reports,key=lambda r:r['mae'])
