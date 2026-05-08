from pathlib import Path
import joblib
import pandas as pd
from app.ml.features import create_features


def predict_anomaly_score(row: dict, model_path: str = "models/isolation_forest.joblib") -> dict:
    path = Path(model_path)
    if not path.exists():
        return {"available": False, "is_anomaly": False, "anomaly_score": 0.0, "message": "Model not found."}

    artifact = joblib.load(path)
    model = artifact["model"]
    columns = artifact["columns"]
    df = create_features(pd.DataFrame([row]))
    X = df[columns]
    prediction = int(model.predict(X)[0])
    raw_score = float(model.decision_function(X)[0])
    anomaly_score = max(0.0, min(1.0, 0.5 - raw_score))
    return {
        "available": True,
        "is_anomaly": prediction == -1,
        "anomaly_score": anomaly_score,
        "message": "Anomaly score generated from Isolation Forest.",
    }
