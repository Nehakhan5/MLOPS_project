from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pandas as pd
from sqlalchemy.orm import Session

from app.db.models import BackfillRun, ReportMetricHistory

REQUIRED_COLUMNS = {"report_id", "kpi_name", "kpi_value", "report_date"}


def backfill_csv(db: Session, csv_path: str, batch_id: str | None = None, partition_output_dir: str | None = None) -> BackfillRun:
    batch_id = batch_id or f"backfill-{uuid4().hex[:10]}"
    run = BackfillRun(source_path=csv_path, batch_id=batch_id, status="started")
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        df = pd.read_csv(csv_path)
        missing = REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise ValueError(f"Missing required columns: {sorted(missing)}")
        df["report_date"] = pd.to_datetime(df["report_date"]).dt.date

        rows = []
        for record in df.to_dict(orient="records"):
            rows.append(
                ReportMetricHistory(
                    report_id=int(record["report_id"]),
                    kpi_name=str(record["kpi_name"]),
                    kpi_value=float(record["kpi_value"]),
                    report_date=record["report_date"],
                    branch_id=record.get("branch_id"),
                    region_id=record.get("region_id"),
                    channel=record.get("channel"),
                    source_system=record.get("source_system", "backfill"),
                    batch_id=batch_id,
                )
            )
        db.bulk_save_objects(rows)
        run.rows_loaded = len(rows)
        run.status = "completed"
        run.finished_at = datetime.utcnow()

        if partition_output_dir:
            write_date_partitions(df, partition_output_dir)
        db.commit()
        db.refresh(run)
        return run
    except Exception as exc:  # noqa: BLE001
        run.status = "failed"
        run.error_message = str(exc)
        run.finished_at = datetime.utcnow()
        db.commit()
        db.refresh(run)
        return run


def write_date_partitions(df: pd.DataFrame, output_dir: str) -> None:
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    df = df.copy()
    df["report_date"] = pd.to_datetime(df["report_date"])
    for dt, group in df.groupby(df["report_date"].dt.date):
        out = root / f"year={dt.year}" / f"month={dt.month:02d}" / f"day={dt.day:02d}"
        out.mkdir(parents=True, exist_ok=True)
        group.to_csv(out / "mis_metrics.csv", index=False)
