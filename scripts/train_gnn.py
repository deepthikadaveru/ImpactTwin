import argparse, json
from impacttwin.gnn.training import load_jsonl, compare_models
p=argparse.ArgumentParser(description='Train and compare ImpactTwin GNN architectures on graph JSONL records.')
p.add_argument('--data',required=True,help='JSONL file using the schema in docs/GNN_TRAINING.md')
p.add_argument('--out',default='models/checkpoints'); p.add_argument('--epochs',type=int,default=60); p.add_argument('--seed',type=int,default=42); p.add_argument('--hidden',type=int,default=64)
a=p.parse_args(); rows=load_jsonl(a.data); print(json.dumps(compare_models(rows,a.out,a.epochs,a.seed,a.hidden),indent=2))
