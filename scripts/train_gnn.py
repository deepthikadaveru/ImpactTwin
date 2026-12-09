import argparse, json
from impacttwin.gnn.training import load_jsonl, compare_models
from impacttwin.gnn.gnnet import iter_gnnet_records
p=argparse.ArgumentParser(description='Train and compare ImpactTwin GNN architectures on graph JSONL records.')
source = p.add_mutually_exclusive_group(required=True)
source.add_argument('--data',help='JSONL file using the schema in docs/GNN_TRAINING.md')
source.add_argument('--gnnet-root',help='Run a capped pilot on official GNNet train and validation archives')
p.add_argument('--max-records',type=int,help='Required maximum number of records per GNNet split')
p.add_argument('--out',default='models/checkpoints'); p.add_argument('--epochs',type=int,default=60); p.add_argument('--seed',type=int,default=42); p.add_argument('--hidden',type=int,default=64)
a = p.parse_args()
if a.gnnet_root:
    if a.max_records is None or a.max_records < 1:
        p.error('--gnnet-root requires a positive --max-records per split')
    rows = list(iter_gnnet_records(a.gnnet_root, 'train', a.max_records, capacity_features=True))
    validation = list(iter_gnnet_records(a.gnnet_root, 'validation', a.max_records, capacity_features=True))
    reports = compare_models(rows, a.out, a.epochs, a.seed, a.hidden, validation_records=validation)
else:
    if a.max_records is not None:
        p.error('--max-records requires --gnnet-root')
    reports = compare_models(load_jsonl(a.data), a.out, a.epochs, a.seed, a.hidden)
print(json.dumps(reports, indent=2))
