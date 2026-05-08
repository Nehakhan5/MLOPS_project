import pandas as pd


def create_features(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    data["report_date"] = pd.to_datetime(data["report_date"])
    data["day_of_week"] = data["report_date"].dt.dayofweek
    data["day_of_month"] = data["report_date"].dt.day
    data["month"] = data["report_date"].dt.month
    data["is_month_end"] = data["report_date"].dt.is_month_end.astype(int)
    data["branch_code"] = data["branch_id"].astype(str).str.extract(r"(\d+)").fillna(0).astype(int)
    data["channel_code"] = data["channel"].astype(str).map({"Mobile": 1, "ATM": 2, "Branch": 3}).fillna(0).astype(int)
    return data


def model_columns() -> list[str]:
    return ["kpi_value", "day_of_week", "day_of_month", "month", "is_month_end", "branch_code", "channel_code"]
