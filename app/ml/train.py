import json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score
from app.ml.features import create_features, model_columns


def train_isolation_forest(csv_path: str = "data/sample_mis_data.csv", model_dir: str = "models") -> dict:
    df = pd.read_csv(csv_path)
    featured = create_features(df)
    cols = model_columns()
    X = featured[cols]

    model = IsolationForest(
        n_estimators=150,
        contamination=0.03,
        random_state=42,
    )
    labels = model.fit_predict(X)
    anomaly_rate = float((labels == -1).mean())

    metrics = {
        "rows": int(len(df)),
        "features": cols,
        "anomaly_rate": anomaly_rate,
        "model_type": "IsolationForest",
    }

    out_dir = Path(model_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    model_path = out_dir / "isolation_forest.joblib"
    joblib.dump({"model": model, "columns": cols, "metrics": metrics}, model_path)

    # Optional MLflow logging. This code will not fail if MLflow is unavailable.
    try:
        import mlflow
        mlflow.set_experiment("ai_alert_management")
        with mlflow.start_run(run_name="isolation_forest_v1"):
            mlflow.log_params({"n_estimators": 150, "contamination": 0.03})
            mlflow.log_metrics({"anomaly_rate": anomaly_rate, "rows": len(df)})
            mlflow.sklearn.log_model(model, "model")
    except Exception as exc:  # noqa: BLE001
        metrics["mlflow_note"] = f"MLflow logging skipped: {exc}"

    metrics_path = out_dir / "isolation_forest_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return {"model_path": str(model_path), "metrics": metrics}
