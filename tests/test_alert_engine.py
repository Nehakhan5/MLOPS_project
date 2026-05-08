from app.services.alert_engine import calculate_rolling_percentile_threshold, calculate_severity, check_alert


def test_threshold_and_alert_detection():
    values = [100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200, 210]
    threshold = calculate_rolling_percentile_threshold(values, sensitivity="medium")
    assert threshold.lower >= 0
    assert threshold.upper > threshold.lower
    assert check_alert(500, threshold.lower, threshold.upper) is True
    assert check_alert(150, threshold.lower, threshold.upper) is False


def test_severity_calculation():
    severity, score = calculate_severity(actual=300, expected_lower=100, expected_upper=200)
    assert severity in {"medium", "high", "critical"}
    assert score > 0
