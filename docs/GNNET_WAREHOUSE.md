# GNNet warehouse feasibility and foundation

The bounded warehouse stores full GNNet result shards for permitted training scenarios. It preserves original decimal text and invalid-value sentinels, and opens the archived observations only at the reveal step in Dataset Explorer. SQLite remains the store for application projects, revisions, predictions, experiment records and history. It also provides the lightweight, rebuildable demonstration search index.

## Local inventory

The inventory walked all four partition directories by filename and file size. It read no protected archive contents. Disk D: had 74,612,170,752 bytes free, about 69.49 GiB, at the audit. Windows reported about 2.34 GiB of available physical memory before the pilot.

| Partition | Inner result archives | Archive bytes | Other files | Other file bytes | Outer distribution package bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training | 4,800 | 7,381,063,556 | 624 | 8,623,761 | 7,383,491,386 |
| Validation | 312 | 2,156,186,294 | 1,350 | 658,760,238 | 2,288,046,324 |
| Test | 156 | 418,899,978 | 1,341 | 627,092,050 | 549,356,853 |
| Test with labels | 156 | 1,093,673,478 | 1,341 | 627,092,050 | 1,225,047,897 |
| Total | 5,424 | 11,049,823,306 | 4,656 | 1,921,568,099 | 11,445,942,460 |

The four inner folders account for about 12.08 GiB of logical file bytes. The outer packages are another 10.66 GiB. Those figures describe both existing copies and do not establish that either copy can be discarded. The available scope is 4,764 eligible training shards containing 7,325,873,608 compressed bytes. The 36 locked training shards and all three other partitions remain outside this importer. [Locked research protocol](experiments/gnnet-campaign/final-protocol.md) · [Independent and official test controls](experiments/gnnet-campaign/model-readiness-20261213.md#evaluation-controls-and-isolation-record)

## Layout and fidelity

| Layer | Identity and payload |
| --- | --- |
| Parquet shard | `split=train/nodes=<size>/<source-gzip-sha256>.parquet`. Keyed by zero-based archive row. Separate binary columns contain original scenario input pointers, configured traffic, path outcomes, directed port and queue outcomes, and stability metadata. Line endings, original precision, inactive paths and all recorded columns survive round trips. |
| DuckDB manifest | Official relative archive key, original compressed SHA-256, uncompressed tar SHA-256, Parquet SHA-256, original bytes, row count and original tar framing. Raw headers, file padding, ancillary embedded members and the archive tail are preserved. The native manifest is bound to the checksum of the locked research reservation. |
| Configuration assets | Shared graph, explicit routing and optional capacity override files are stored once by SHA-256 of original bytes. Per-archive aliases preserve their original relative file paths. The application index deduplicates canonical topology and route identities across scenarios. |
| Application search index | Scenario identities, source hashes, topology and route identities, and the configuration-only size, intensity, directed load and hop measures. The warehouse import stores no per-flow or outcome rows in SQLite. Existing SQLite-backed demonstrations remain compatible. |

Parquet projects columns on read. Configuration requests select original topology and routing assets and the input and traffic columns. Reveal requests read the path outcome and directed port/queue columns after the prediction run is committed. The label parser uses the same native-unit metadata and validity masks as the existing Dataset Explorer. It preserves recorded bandwidth as a simulator field and represents unknowns as null in API responses. [DuckDB 1.4 COPY and Zstandard options](https://duckdb.org/docs/1.4/sql/statements/copy) · [DuckDB Parquet projection](https://duckdb.org/docs/stable/data/parquet/overview) · [Dataset Explorer units and contracts](DATASET_EXPLORER.md)

Each ingest process writes at most 12 explicitly selected nonreserved training shards. It uses one DuckDB thread, a 192 MB DuckDB memory limit, a 48 MiB uncompressed limit per shard, and a 4 GiB volume reserve. Each shard is written to a pending file, reconstructed, verified against its full original tar SHA-256 and published before its manifest transaction commits. Readers only see committed manifest entries. If the process stops after the move and before commit, the next ingest rebuilds and verifies the orphan. Re-running a published shard checks original, asset and Parquet hashes. Ingest and app serving are separate operations for the same local DuckDB file.

## Bounded measurements

The pilot used six initial archives and six additional seeded archives, one per size in each batch. Each shard has 25 scenarios. The parity timing uses rows 0, 12 and 24 of each shard. It measures full-row reads and then configuration, target and port reconstruction in separate steps. The two readers decoded 36 scenarios, 51,900 active path outcomes and 6,736 directed port/queue observations to the exact same SHA-256, `ea5cb0aefe0f267473bee4f39e52bd2f002fbe22c3b3a8b0707523b498b86a98`. All 300 scenarios also passed the stronger uncompressed-tar byte check at ingest.

The benchmark uses separate local CPU processes and a warm filesystem. Median and P95 apply to 36 operations per reader. The original result archives for the 12-shard cohort total 18,060,695 bytes, before their external topology and routing files.

| Layout | Stored bytes | Ingest wall time | Full-row retrieval median / P95 | Scenario reconstruction median / P95 | Peak read process |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original gzip shards | 18,060,695 plus assets | Existing files | 86.856 / 160.561 ms | 260.033 / 612.321 ms | 287.9 MiB |
| Zstandard level 3 and uncompressed manifest assets | 26,301,705 | 19.728 s | 42.892 / 126.651 ms | 258.307 / 625.581 ms | 323.6 MiB |
| Zstandard level 12 and compressed manifest assets | 20,430,617 | 28.480 s | 42.979 / 124.286 ms | 244.958 / 565.503 ms | 320.5 MiB |

The packed warehouse consists of 15,699,737 bytes of Parquet and a 4,730,880-byte manifest with 222 deduplicated assets. It uses 13.1% more bytes than the 12 source archives alone. The source asset overhead for the full training partition is 8,623,761 bytes. The peak ingest working set was 368.6 MiB. A repeat of the first six shards inserted zero new archives. The two archive ingestion batches and duplicate check ran as separate processes.

The packed layout is the implemented foundation. Applying the sample's Parquet-only ratio to the 4,764 eligible training archives gives an illustrative 5.93 GiB before any manifest overhead. Applying the full pilot's ratio gives a separate 7.72 GiB illustration, compared with 6.82 GiB of current eligible archive bytes. Neither illustration is a size guarantee. Small-shard overhead, shared assets and workload distributions affect the allocation when scaled. Faster retrieval alone leaves the total one-pass benchmark nearly unchanged because the scenario and observation decoding remains necessary. Keep the archive-backed store primary for bulk research and use the warehouse for bounded application serving. Bulk replacement has no demonstrated disk-saving case.

## API and archive restoration

Set `GNNET_WAREHOUSE_DIR` and seed the application database with the warehouse index. `/api/dataset-explorer/scenarios` accepts `split=train` and the existing size, topology, traffic, load, congestion, hop and random selection filters. Queries specifying a protected or unindexed partition return zero results. Scenario details and preview report `storage: warehouse` when served from a verified shard. Studio save, blind prediction, reveal and saved history keep their existing endpoints and use the same canonical configuration identity.

The restore command recreates the supported archive layout and all referenced assets in a separate destination. Reconstructed gzip yields the exact original uncompressed tar stream and identical parser inputs and observations. The regenerated gzip wrapper can have a different compressed SHA-256. The archive adapter supports the legacy parser, but publisher-checksum-bound Kaggle transfer, independent evaluation and exact artifact verification still require the matching original compressed files.

The isolated application import indexed 300 scenarios, eight topology identities, 214 routing identities and 432,500 active flows in 44.689 seconds. For a live 25-node demo, the four checkpoints reproduced the earlier SQLite-backed predictions exactly across 600 flows, including model identities and abstentions. First prediction took 1.361 seconds and the reveal took 690 ms and included 112 directed port observations. The measured end-to-end timings include local HTTP, model loading where applicable and application persistence.

## Reproduce locally

Use an empty work folder under `data/processed` and the existing portable DuckDB 1.4.3 wheel. Preserve prior evidence when repeating experiments.

```powershell
$work = 'data/processed/gnnet-warehouse-reproduction'
New-Item -ItemType Directory $work
$env:PYTHONPATH = (Resolve-Path 'data/processed/gnnet-dataset-20261214/duckdb-portable').Path
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$py = './.venv/Scripts/python.exe'
& $py scripts/gnnet_warehouse.py audit
& $py scripts/gnnet_warehouse.py ingest --warehouse "$work/warehouse" --batch first
& $py scripts/gnnet_warehouse.py ingest --warehouse "$work/warehouse" --batch spread
& $py scripts/gnnet_warehouse.py ingest --warehouse "$work/warehouse" --batch first
& $py scripts/gnnet_warehouse.py benchmark --mode archive --batch pilot
& $py scripts/gnnet_warehouse.py benchmark --warehouse "$work/warehouse" --mode warehouse
& $py scripts/gnnet_warehouse.py restore --warehouse "$work/warehouse" --archive '25/results_25_400-2000_0_24.tar.gz' --out "$work/legacy-restore"
$env:DATABASE_URL = "sqlite:///./$work/catalog.db"
$env:GNNET_WAREHOUSE_DIR = (Resolve-Path "$work/warehouse").Path
$env:GNNET_RESEARCH_MODEL_DIR = 'data/processed/gnnet-validation-20261213/registry-seed-20261212'
& $py scripts/ingest_gnnet_demo.py --warehouse $env:GNNET_WAREHOUSE_DIR --database-url $env:DATABASE_URL
& $py -m uvicorn impacttwin.main:app --host 127.0.0.1 --port 8016
```

## Reversible migration and protected cohorts

Keep the current folders active for legacy readers and keep the original distribution packages. Use the warehouse-backed catalog as the optional application read path for approved training examples. Disable warehouse serving by clearing `GNNET_WAREHOUSE_DIR` and restart the API to reopen the legacy SQLite catalog. For warehouse-only examples, exported Studio projects retain their complete canonical configuration.

A future backup should keep the original compressed packages in a separate verified local backup, paired with a checksum inventory and a sampled restoration drill. Protected partitions and locked training shards can move as opaque, checksum-bound original bytes to a restricted backup volume under separate authorization. Archive interpretation and evaluation continue through the existing checksum-bound gates. Keep protected packages outside DuckDB paths and the application index. Publisher package integrity and restored contents must be checked before relying on an alternate copy. Reserve independent space for raw retention and verify the full file inventory before any later deletion decision.

| Original folder | Eventual disposition |
| --- | --- |
| `gnnet-ch21-dataset-train` | A local working copy could be retired after complete manifest verification, preservation of all unreferenced configuration assets and original compressed files, successful legacy/Kaggle consumer checks, and evidence that the alternative is worth the operational cost. The 36 locked training shards need a restricted original-byte backup. |
| `gnnet-ch21-dataset-validation`, `gnnet-ch21-dataset-test`, `gnnet-ch21-dataset-test-with-labels` | Keep outside the application warehouse. Any later local working-copy retirement depends on a separately authorized, independently verified backup of the original bytes and a verified restore procedure that preserves evaluator path identities and approvals. |

Today the verified removable storage is **zero bytes**. This milestone inspects the available inventory and keeps every original folder in place.
