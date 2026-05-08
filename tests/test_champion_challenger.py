from datetime import date

from app.db.models import AlertConfig
from app.ml.champion_challenger import deterministic_bucket, select_variant_configs
from app.schemas import MetricIn


def _metric():
    return MetricIn(
        report_id=1,
        kpi_name="failed_transaction_count",
        kpi_value=999,
        report_date=date(2026, 5, 7),
        branch_id="B001",
        region_id="R1",
        channel="Mobile",
    )


def test_deterministic_bucket_is_stable():
    assert deterministic_bucket(_metric()) == deterministic_bucket(_metric())
    assert 0 <= deterministic_bucket(_metric()) < 100


def test_select_variant_configs_returns_existing_when_no_ab_test():
    cfg = AlertConfig(
        report_id=1,
        kpi_name="failed_transaction_count",
        lower_threshold=10,
        upper_threshold=100,
        variant_name="champion",
        traffic_percent=100,
    )
    assert select_variant_configs([cfg], _metric()) == [cfg]
