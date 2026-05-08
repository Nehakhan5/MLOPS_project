from pathlib import Path
import numpy as np
import pandas as pd

np.random.seed(42)

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

reports = {
    1: {
        "name": "Daily Transaction Summary",
        "kpis": {
            "transaction_count": (10000, 1800),
            "transaction_amount": (150000000, 25000000),
            "failed_transaction_count": (180, 60),
        },
    },
    2: {
        "name": "ATM Cash Availability Report",
        "kpis": {
            "atm_cash_balance": (900000, 180000),
            "atm_cash_out_count": (8, 3),
        },
    },
    3: {
        "name": "Loan Portfolio Report",
        "kpis": {
            "loan_disbursement_amount": (45000000, 9000000),
            "npl_ratio": (4.5, 1.2),
        },
    },
}

branches = ["B001", "B002", "B003", "B004", "B005"]
regions = {"B001": "R1", "B002": "R1", "B003": "R2", "B004": "R2", "B005": "R3"}
channels = ["Mobile", "ATM", "Branch"]
dates = pd.date_range(end="2026-05-06", periods=180, freq="D")

rows = []
for report_id, report in reports.items():
    for branch in branches:
        branch_multiplier = 1 + (int(branch[-1]) - 3) * 0.06
        for channel in channels:
            channel_multiplier = {"Mobile": 1.18, "ATM": 0.75, "Branch": 0.95}[channel]
            for day in dates:
                dow_multiplier = 1.08 if day.dayofweek in [0, 4] else 1.0
                month_end_multiplier = 1.18 if day.is_month_end else 1.0
                for kpi_name, (mean, std) in report["kpis"].items():
                    base = mean * branch_multiplier * channel_multiplier * dow_multiplier * month_end_multiplier
                    value = np.random.normal(base, std)
                    value = max(value, 0)

                    # Inject realistic anomalies in the last week for demo.
                    if day >= pd.Timestamp("2026-05-01") and branch == "B001" and channel == "Mobile":
                        if kpi_name == "failed_transaction_count":
                            value *= 4.5
                        if kpi_name == "transaction_count":
                            value *= 0.45
                        if kpi_name == "atm_cash_balance":
                            value *= 0.25

                    rows.append(
                        {
                            "report_id": report_id,
                            "report_name": report["name"],
                            "kpi_name": kpi_name,
                            "kpi_value": round(float(value), 2),
                            "report_date": day.date().isoformat(),
                            "branch_id": branch,
                            "region_id": regions[branch],
                            "channel": channel,
                        }
                    )

out = pd.DataFrame(rows)
out.to_csv(DATA_DIR / "sample_mis_data.csv", index=False)
print(f"Generated {len(out)} rows at {DATA_DIR / 'sample_mis_data.csv'}")
