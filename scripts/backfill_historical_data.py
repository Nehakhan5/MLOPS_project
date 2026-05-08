from pathlib import Path
import argparse
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import SessionLocal, init_db
from app.services.backfill_service import backfill_csv


def main():
    parser = argparse.ArgumentParser(description="Backfill historical MIS KPI data from CSV into database and date partitions.")
    parser.add_argument("--csv", default="data/sample_mis_data.csv")
    parser.add_argument("--batch-id", default=None)
    parser.add_argument("--partitions", default="data/backfill_partitions")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        run = backfill_csv(db, args.csv, args.batch_id, args.partitions)
        print({
            "id": run.id,
            "status": run.status,
            "rows_loaded": run.rows_loaded,
            "batch_id": run.batch_id,
            "error_message": run.error_message,
        })
    finally:
        db.close()


if __name__ == "__main__":
    main()
