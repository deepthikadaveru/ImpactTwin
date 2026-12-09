import argparse, json
from hashlib import sha256
from pathlib import Path
from impacttwin.gnn.training import load_jsonl, compare_models
from impacttwin.gnn.gnnet import iter_gnnet_records
from impacttwin.gnn.gnnet_cache import read_scenario_cache, write_scenario_cache
p=argparse.ArgumentParser(description='Train and compare ImpactTwin GNN architectures on graph JSONL records.')
source = p.add_mutually_exclusive_group(required=True)
source.add_argument('--data',help='JSONL file using the schema in docs/GNN_TRAINING.md')
source.add_argument('--gnnet-root',help='Run a capped pilot on official GNNet train and validation archives')
p.add_argument('--max-records',type=int,help='Required maximum number of records per GNNet split')
p.add_argument('--paths-per-scenario',type=int,help='Sample this many paths per selected GNNet scenario')
p.add_argument('--sampling-seed',type=int,help='Training sample seed, independent of model seed; defaults to --seed')
p.add_argument('--train-archives-per-stratum',type=int,default=1)
p.add_argument('--validation-archives-per-stratum',type=int,default=1)
p.add_argument('--validation-paths-per-scenario',type=int)
p.add_argument('--validation-seed',type=int,help='Keep validation sampling fixed across training seeds')
p.add_argument('--compact-cache-dir',type=Path,help='Write and verify a fresh compact cache for the seeded pilot')
p.add_argument('--out',default='models/checkpoints'); p.add_argument('--epochs',type=int,default=60); p.add_argument('--seed',type=int,default=42); p.add_argument('--hidden',type=int,default=64)
a = p.parse_args()
extra_sampling = (a.sampling_seed is not None or a.train_archives_per_stratum != 1 or a.validation_archives_per_stratum != 1
                  or a.validation_paths_per_scenario is not None or a.validation_seed is not None)
if a.gnnet_root:
    if a.max_records is None or a.max_records < 1:
        p.error('--gnnet-root requires a positive --max-records per split')
    if a.paths_per_scenario is not None and a.paths_per_scenario < 1:
        p.error('--paths-per-scenario must be positive')
    if extra_sampling and a.paths_per_scenario is None:
        p.error('GNNet sampling overrides require --paths-per-scenario')
    if a.compact_cache_dir and a.paths_per_scenario is None:
        p.error('--compact-cache-dir requires --paths-per-scenario')
    if a.compact_cache_dir:
        a.compact_cache_dir.mkdir(parents=True, exist_ok=False)
    partitions = []
    sampling_manifest = {}
    for split in ('train', 'validation'):
        seed = a.seed if a.paths_per_scenario is not None else None
        if a.sampling_seed is not None:
            seed = a.sampling_seed
        paths = a.paths_per_scenario
        archives = a.train_archives_per_stratum
        if split == 'validation':
            archives = a.validation_archives_per_stratum
            if a.validation_seed is not None:
                seed = a.validation_seed
            if a.validation_paths_per_scenario is not None:
                paths = a.validation_paths_per_scenario
        direct = list(iter_gnnet_records(a.gnnet_root, split, a.max_records, capacity_features=True,
                                         sample_seed=seed, paths_per_scenario=paths, archives_per_stratum=archives))
        checksum = sha256()
        for row in direct:
            checksum.update((json.dumps(row, sort_keys=True) + '\n').encode())
        sampling_manifest[split] = {
            'seed': seed, 'archives_per_stratum': archives, 'paths_per_scenario': paths,
            'sample_ids': [row['sample_id'] for row in direct],
            'record_sha256': checksum.hexdigest(),
        }
        if a.compact_cache_dir:
            path = a.compact_cache_dir / f'{split}.jsonl.gz'
            write_scenario_cache(path, direct)
            compact = list(read_scenario_cache(path))
            if compact != direct:
                raise RuntimeError(f'Compact GNNet records differ from direct reads for {split}')
            partitions.append(compact)
        else:
            partitions.append(direct)
    rows, validation = partitions
    output = Path(a.out)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'sampling_manifest.json').write_text(json.dumps(sampling_manifest, indent=2), encoding='utf-8')
    reports = compare_models(rows, a.out, a.epochs, a.seed, a.hidden, validation_records=validation)
else:
    if a.max_records is not None or a.paths_per_scenario is not None or a.compact_cache_dir or extra_sampling:
        p.error('GNNet sampling and cache options require --gnnet-root')
    reports = compare_models(load_jsonl(a.data), a.out, a.epochs, a.seed, a.hidden)
print(json.dumps(reports, indent=2))
