from pathlib import Path
import argparse
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import SessionLocal, init_db
from app.ml.retraining_orchestrator import run_retraining_pipeline


def main():
    parser = argparse.ArgumentParser(description="Run drift-aware scheduled retraining locally.")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--trigger-type", default="local_cron")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        result = run_retraining_pipeline(db, force=args.force, trigger_type=args.trigger_type)
        print(result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
