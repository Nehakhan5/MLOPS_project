import pandas as pd
from app.ml.predict import predict_anomaly_score


def evaluate_recent_rows(csv_path: str = "data/sample_mis_data.csv", limit: int = 50) -> dict:
    df = pd.read_csv(csv_path).tail(limit)
    scores = [predict_anomaly_score(row.to_dict()).get("anomaly_score", 0.0) for _, row in df.iterrows()]
    return {
        "evaluated_rows": int(len(df)),
        "avg_anomaly_score": float(sum(scores) / max(len(scores), 1)),
        "max_anomaly_score": float(max(scores) if scores else 0.0),
    }
