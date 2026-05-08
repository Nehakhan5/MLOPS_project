from pathlib import Path

import pandas as pd

from app.services.monitoring_service import population_stability_index
from app.services.backfill_service import write_date_partitions


def test_psi_detects_distribution_shift():
    reference = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109] * 5
    current = [300, 301, 302, 303, 304, 305, 306, 307, 308, 309] * 5
    assert population_stability_index(reference, current) > 0


def test_backfill_writes_date_partitions(tmp_path: Path):
    df = pd.DataFrame(
        {
            "report_id": [1, 1],
            "kpi_name": ["transaction_count", "transaction_count"],
            "kpi_value": [100, 120],
            "report_date": ["2026-05-01", "2026-05-02"],
        }
    )
    write_date_partitions(df, str(tmp_path))
    assert (tmp_path / "year=2026" / "month=05" / "day=01" / "mis_metrics.csv").exists()
