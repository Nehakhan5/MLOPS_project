from __future__ import annotations

from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str


class ReportOut(BaseModel):
    id: int
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class KPIOut(BaseModel):
    id: int
    report_id: int
    kpi_name: str
    display_name: str
    unit: str | None = None

    model_config = ConfigDict(from_attributes=True)


class MetricIn(BaseModel):
    report_id: int
    kpi_name: str
    kpi_value: float
    report_date: date
    branch_id: str | None = None
    region_id: str | None = None
    channel: str | None = None
    source_system: str | None = "MIS"
    batch_id: str | None = None


class AlertRecommendationRequest(BaseModel):
    report_id: int
    kpi_name: str
    dimension_level: str = "branch"
    branch_id: str | None = None
    region_id: str | None = None
    channel: str | None = None
    sensitivity: str = Field(default="medium", pattern="^(low|medium|high)$")
    method: str = "rolling_percentile"


class AlertConfigCreate(BaseModel):
    report_id: int
    kpi_name: str
    dimension_level: str = "branch"
    branch_id: str | None = None
    region_id: str | None = None
    channel: str | None = None
    method: str = "manual"
    lower_threshold: float
    upper_threshold: float
    sensitivity: str = "medium"
    severity: str = "medium"
    reason: str | None = None
    is_ai_recommended: bool = False
    variant_name: str = "champion"
    traffic_percent: int = 100
    experiment_name: str | None = None


class AlertConfigOut(BaseModel):
    id: int
    report_id: int
    kpi_name: str
    dimension_level: str
    branch_id: str | None = None
    region_id: str | None = None
    channel: str | None = None
    method: str
    lower_threshold: float
    upper_threshold: float
    sensitivity: str
    severity: str
    confidence_score: float
    reason: str | None = None
    is_ai_recommended: bool
    status: str
    variant_name: str = "champion"
    traffic_percent: int = 100
    experiment_name: str | None = None
    created_by: str | None = None
    approved_by: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AlertEventOut(BaseModel):
    id: int
    alert_config_id: int | None = None
    report_id: int
    kpi_name: str
    branch_id: str | None = None
    region_id: str | None = None
    channel: str | None = None
    actual_value: float
    expected_lower: float
    expected_upper: float
    anomaly_score: float
    severity: str
    alert_message: str
    explainability: str | None = None
    model_version: str | None = None
    experiment_group: str | None = None
    status: str
    duplicate_count: int = 0
    suppressed_count: int = 0
    sla_due_at: datetime | None = None
    sla_breached: bool = False
    acknowledged_at: datetime | None = None
    closed_at: datetime | None = None
    notification_status: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FeedbackCreate(BaseModel):
    feedback: str = Field(pattern="^(true_alert|false_positive|duplicate|not_important)$")
    comment: str | None = None


class FeedbackOut(BaseModel):
    id: int
    alert_event_id: int
    feedback: str
    comment: str | None = None
    given_by: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TrainResponse(BaseModel):
    model_name: str
    model_version: str
    model_path: str
    metrics: dict


class RetrainRequest(BaseModel):
    force: bool = False
    trigger_type: str = "manual"


class RetrainResponse(BaseModel):
    run_id: int
    status: str
    action_taken: str
    drift_detected: bool
    max_psi_score: float
    old_model_version: str | None = None
    new_model_version: str | None = None
    message: str
    metrics: dict = {}


class RollbackRequest(BaseModel):
    model_name: str = "isolation_forest"
    reason: str = "manual rollback"


class DriftReport(BaseModel):
    report_id: int
    kpi_name: str
    psi_score: float
    drift_detected: bool
    message: str


class ABTestCreate(BaseModel):
    name: str
    report_id: int
    kpi_name: str
    champion_config_id: int
    challenger_config_id: int
    champion_traffic_percent: int = 90
    challenger_traffic_percent: int = 10


class BackfillRequest(BaseModel):
    csv_path: str = "data/sample_mis_data.csv"
    batch_id: str | None = None
    partition_output_dir: str = "data/backfill_partitions"


class NotificationTestRequest(BaseModel):
    channel: str = Field(pattern="^(email|slack|pagerduty|opsgenie)$")
    target: str | None = None
    message: str = "Test notification from AI Alert Management"
