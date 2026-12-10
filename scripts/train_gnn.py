import argparse, gzip, json
from collections import defaultdict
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
p.add_argument('--validation-sha256',help='Require this validation record fingerprint before training')
p.add_argument('--development-selection',type=Path,help='Score on a separate frozen official validation manifest')
p.add_argument('--training-selection',type=Path,help='Path manifest from sample_gnnet_coverage.py')
p.add_argument('--sampling-method',choices=('random_paths', 'seeded', 'coverage'))
p.add_argument('--compact-cache-dir',type=Path,help='Write and verify a fresh compact cache for the seeded pilot')
p.add_argument('--order-seed',type=int,help='Independent seed for training order, dropout and Random Forest')
p.add_argument('--paths-per-update',type=int,default=1,help='Accumulate this many path gradients per optimizer update')
p.add_argument('--early-stop-patience',type=int,default=12)
p.add_argument('--early-stop-min-epochs',type=int,default=1)
p.add_argument('--early-stop-min-delta',type=float,default=1e-8)
p.add_argument('--route-aware-rf',action='store_true',help='Include route, endpoint and graph summaries in the GNNet RF baseline')
p.add_argument('--out',default='models/checkpoints'); p.add_argument('--epochs',type=int,default=60); p.add_argument('--seed',type=int,default=42); p.add_argument('--hidden',type=int,default=64)
a = p.parse_args()
training_options = dict(order_seed=a.order_seed, patience=a.early_stop_patience,
                        min_epochs=a.early_stop_min_epochs, min_delta=a.early_stop_min_delta,
                        route_aware_rf=a.route_aware_rf, paths_per_update=a.paths_per_update)
extra_sampling = (a.sampling_seed is not None or a.train_archives_per_stratum != 1 or a.validation_archives_per_stratum != 1
                  or a.validation_paths_per_scenario is not None or a.validation_seed is not None
                  or a.validation_sha256 is not None)
if a.gnnet_root:
    if a.max_records is None or a.max_records < 1:
        p.error('--gnnet-root requires a positive --max-records per split')
    if a.paths_per_scenario is not None and a.paths_per_scenario < 1:
        p.error('--paths-per-scenario must be positive')
    if bool(a.training_selection) != bool(a.sampling_method):
        p.error('--training-selection and --sampling-method must be supplied together')
    if extra_sampling and a.paths_per_scenario is None:
        p.error('GNNet sampling overrides require --paths-per-scenario')
    if a.compact_cache_dir and a.paths_per_scenario is None:
        p.error('--compact-cache-dir requires --paths-per-scenario')
    if a.compact_cache_dir:
        a.compact_cache_dir.mkdir(parents=True, exist_ok=False)
    partitions = []
    sampling_manifest = {}
    exact_train = None
    if a.training_selection:
        if a.sampling_seed is None:
            p.error('--training-selection requires --sampling-seed')
        opener = gzip.open if a.training_selection.suffix == '.gz' else open
        with opener(a.training_selection, 'rt', encoding='utf-8') as stream:
            selection = json.load(stream)
        cohort = selection['cohorts'][f'{a.sampling_seed}:{a.sampling_method}']
        if str(a.max_records) not in cohort['metrics']:
            p.error('--max-records must match a budget in the selection manifest')
        exact_train = defaultdict(dict)
        for scenario, index in cohort['paths'][:a.max_records]:
            archive, row, sim_id = scenario.rsplit(':', 2)
            exact_train[archive].setdefault(int(row), (sim_id, []))[1].append(index)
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
        selected = exact_train if split == 'train' else None
        direct = list(iter_gnnet_records(a.gnnet_root, split, a.max_records, capacity_features=True,
                                         sample_seed=seed if selected is None else None, paths_per_scenario=paths,
                                         archives_per_stratum=archives, path_manifest=selected))
        checksum = sha256()
        for row in direct:
            checksum.update((json.dumps(row, sort_keys=True) + '\n').encode())
        if split == 'validation' and a.validation_sha256 and checksum.hexdigest() != a.validation_sha256:
            raise ValueError('GNNet validation fingerprint differs from the predefined benchmark')
        sampling_manifest[split] = {
            'seed': seed,
            'sample_ids': [row['sample_id'] for row in direct],
            'record_sha256': checksum.hexdigest(),
        }
        if selected is None:
            sampling_manifest[split].update(archives_per_stratum=archives, paths_per_scenario=paths)
        else:
            sampling_manifest[split].update(sampling_method=a.sampling_method,
                                            source_audit_sha256=selection['audit_manifest_sha256'],
                                            budget=a.max_records)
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
    development = None
    if a.development_selection:
        with gzip.open(a.development_selection, 'rt', encoding='utf-8') as stream:
            benchmark = json.load(stream)
        if benchmark['split'] != 'validation' or benchmark['historical_record_sha256'] != sampling_manifest['validation']['record_sha256']:
            raise ValueError('Expanded benchmark requires its recorded checkpoint-validation cohort')
        selection = defaultdict(dict)
        membership = defaultdict(list)
        for group, pairs in benchmark['groups'].items():
            for scenario, index in pairs:
                archive, row, sim = scenario.rsplit(':', 2)
                directory, filename = archive.rsplit('/', 1)
                src, dst = divmod(index, int(directory.rsplit('/', 1)[1]))
                sample_id = f"validation:{directory}:{Path(filename).stem}:{sim}:{src}:{dst}"
                membership[sample_id].append(group)
                indices = selection[archive].setdefault(int(row), (sim, []))[1]
                if index not in indices:
                    indices.append(index)
        for scenarios in selection.values():
            for _, indices in scenarios.values():
                indices.sort()
        development = list(iter_gnnet_records(a.gnnet_root, 'validation', benchmark['records'], True,
                                              path_manifest=selection))
        digest = sha256()
        for row in development:
            digest.update((json.dumps(row, sort_keys=True) + '\n').encode())
            row['development_slices'] = sorted(membership[row['sample_id']])
        if digest.hexdigest() != benchmark['record_sha256']:
            raise ValueError('Expanded development benchmark fingerprint differs')
        sampling_manifest['development'] = {'records': len(development), 'record_sha256': digest.hexdigest()}
    output = Path(a.out)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'sampling_manifest.json').write_text(json.dumps(sampling_manifest, indent=2), encoding='utf-8')
    reports = compare_models(rows, a.out, a.epochs, a.seed, a.hidden, validation_records=validation,
                             development_records=development, **training_options)
else:
    if (a.max_records is not None or a.paths_per_scenario is not None or a.compact_cache_dir
            or a.training_selection or a.sampling_method or a.development_selection or extra_sampling):
        p.error('GNNet sampling and cache options require --gnnet-root')
    reports = compare_models(load_jsonl(a.data), a.out, a.epochs, a.seed, a.hidden, **training_options)
print(json.dumps(reports, indent=2))
