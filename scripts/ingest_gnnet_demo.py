"""Index the approved GNNet demonstration cohort into an explicit application database."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from impacttwin.db import Base
from impacttwin.services.dataset_catalog import CACHE_LIMIT, ingest
from impacttwin.services.gnnet_examples import source_root
from impacttwin.services.gnnet_warehouse import open_warehouse
from impacttwin.services.warehouse_catalog import index_warehouse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--train-root", type=Path, default=source_root())
    parser.add_argument("--warehouse", type=Path)
    args = parser.parse_args()
    engine = create_engine(args.database_url)
    started = perf_counter()
    with engine.begin() as connection:
        if engine.dialect.name == "sqlite":
            page_size = connection.exec_driver_sql("PRAGMA page_size").scalar_one()
            pages = connection.exec_driver_sql("PRAGMA page_count").scalar_one()
            if pages * page_size >= CACHE_LIMIT:
                raise ValueError("The selected SQLite database has reached the 2 GiB ingest budget.")
            connection.exec_driver_sql(f"PRAGMA max_page_count={CACHE_LIMIT // page_size}")
        Base.metadata.create_all(connection, tables=[
            table for table in Base.metadata.sorted_tables if table.name.startswith("dataset_")
        ])
        with Session(connection, autoflush=False) as db:
            if args.warehouse is None:
                counts = ingest(db, args.train_root)
            else:
                with open_warehouse(args.warehouse) as warehouse:
                    counts = index_warehouse(db, warehouse)
            db.commit()
    print(json.dumps(counts | {"wall_seconds": round(perf_counter() - started, 3)}, indent=2))
    engine.dispose()


if __name__ == "__main__":
    main()
