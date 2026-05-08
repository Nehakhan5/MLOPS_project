from dataclasses import dataclass
from typing import Iterable
import numpy as np


@dataclass
class ThresholdResult:
    lower: float
    upper: float
    mean: float
    std: float
    confidence_score: float
    method: str


def _clean_values(values: Iterable[float]) -> np.ndarray:
    arr = np.array([float(v) for v in values if v is not None], dtype=float)
    arr = arr[~np.isnan(arr)]
    return arr


def calculate_mean_std_threshold(values: Iterable[float], sensitivity: str = "medium") -> ThresholdResult:
    arr = _clean_values(values)
    if arr.size < 5:
        raise ValueError("At least 5 historical values are required to calculate threshold.")

    multiplier = {"low": 4.0, "medium": 3.0, "high": 2.0}.get(sensitivity, 3.0)
    mean = float(arr.mean())
    std = float(arr.std(ddof=1)) if arr.size > 1 else 0.0
    lower = max(0.0, mean - multiplier * std)
    upper = mean + multiplier * std
    confidence = min(0.95, 0.45 + arr.size / 300)
    return ThresholdResult(lower=lower, upper=upper, mean=mean, std=std, confidence_score=confidence, method="mean_std")


def calculate_rolling_percentile_threshold(values: Iterable[float], sensitivity: str = "medium") -> ThresholdResult:
    arr = _clean_values(values)
    if arr.size < 10:
        raise ValueError("At least 10 historical values are required to calculate rolling percentile threshold.")

    percentile_map = {
        "low": (1, 99),
        "medium": (5, 95),
        "high": (10, 90),
    }
    low_p, high_p = percentile_map.get(sensitivity, (5, 95))
    lower = max(0.0, float(np.percentile(arr, low_p)))
    upper = float(np.percentile(arr, high_p))
    mean = float(arr.mean())
    std = float(arr.std(ddof=1)) if arr.size > 1 else 0.0
    confidence = min(0.98, 0.50 + arr.size / 250)
    return ThresholdResult(lower=lower, upper=upper, mean=mean, std=std, confidence_score=confidence, method="rolling_percentile")


def calculate_severity(actual: float, expected_lower: float, expected_upper: float) -> tuple[str, float]:
    center = (expected_lower + expected_upper) / 2
    if center <= 0:
        center = max(expected_upper, actual, 1.0)

    if actual < expected_lower:
        deviation = abs(expected_lower - actual) / center
    elif actual > expected_upper:
        deviation = abs(actual - expected_upper) / center
    else:
        deviation = 0.0

    if deviation >= 0.50:
        return "critical", float(deviation)
    if deviation >= 0.25:
        return "high", float(deviation)
    if deviation >= 0.10:
        return "medium", float(deviation)
    return "low", float(deviation)


def check_alert(actual: float, lower: float, upper: float) -> bool:
    return bool(actual < lower or actual > upper)


def build_alert_message(kpi_name: str, actual: float, lower: float, upper: float, severity: str) -> str:
    direction = "below" if actual < lower else "above"
    return (
        f"{severity.upper()} alert: {kpi_name} is {direction} expected range. "
        f"Actual={actual:.2f}, Expected range={lower:.2f}-{upper:.2f}."
    )


def build_explainability(kpi_name: str, actual: float, lower: float, upper: float, method: str, history_count: int) -> str:
    return (
        f"The KPI '{kpi_name}' was evaluated using {method}. "
        f"Based on {history_count} historical records, normal range is {lower:.2f} to {upper:.2f}. "
        f"The current value is {actual:.2f}, therefore it is considered anomalous."
    )
