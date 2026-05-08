from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pathlib import Path
import pandas as pd
from app.db.database import SessionLocal, init_db
from app.db.models import Report, ReportKPI, ReportMetricHistory

REPORT_DEFINITIONS = {
    1: {
        "name": "Daily Transaction Summary",
        "description": "Daily transaction volume, amount, and failed transaction monitoring.",
        "kpis": {
            "transaction_count": ("Transaction Count", "count"),
            "transaction_amount": ("Transaction Amount", "PKR"),
            "failed_transaction_count": ("Failed Transaction Count", "count"),
        },
    },
    2: {
        "name": "ATM Cash Availability Report",
        "description": "ATM cash balance and cash-out trend monitoring.",
        "kpis": {
            "atm_cash_balance": ("ATM Cash Balance", "PKR"),
            "atm_cash_out_count": ("ATM Cash Out Count", "count"),
        },
    },
    3: {
        "name": "Loan Portfolio Report",
        "description": "Loan disbursement and non-performing loan ratio monitoring.",
        "kpis": {
            "loan_disbursement_amount": ("Loan Disbursement Amount", "PKR"),
            "npl_ratio": ("NPL Ratio", "%"),
        },
    },
}


def seed():
    init_db()
    db = SessionLocal()
    try:
        for report_id, definition in REPORT_DEFINITIONS.items():
            report = db.get(Report, report_id)
            if not report:
                report = Report(id=report_id, name=definition["name"], description=definition["description"])
                db.add(report)
                db.commit()
            for kpi_name, (display_name, unit) in definition["kpis"].items():
                exists = db.query(ReportKPI).filter_by(report_id=report_id, kpi_name=kpi_name).first()
                if not exists:
                    db.add(ReportKPI(report_id=report_id, kpi_name=kpi_name, display_name=display_name, unit=unit))
        db.commit()

        csv_path = Path("data/sample_mis_data.csv")
        if not csv_path.exists():
            raise FileNotFoundError("Run scripts/generate_sample_data.py first.")
        df = pd.read_csv(csv_path)

        existing = db.query(ReportMetricHistory).count()
        if existing > 0:
            print(f"Database already has {existing} metric rows. Skipping metric seed.")
            return

        records = [
            ReportMetricHistory(
                report_id=int(row.report_id),
                kpi_name=row.kpi_name,
                kpi_value=float(row.kpi_value),
                report_date=pd.to_datetime(row.report_date).date(),
                branch_id=row.branch_id,
                region_id=row.region_id,
                channel=row.channel,
            )
            for row in df.itertuples(index=False)
        ]
        db.bulk_save_objects(records)
        db.commit()
        print(f"Seeded {len(records)} metric rows.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
