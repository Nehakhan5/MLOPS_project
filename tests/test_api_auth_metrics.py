from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_auth_token_endpoint():
    response = client.post("/auth/token", json={"username": "admin", "password": "admin123"})
    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["role"] == "Admin"


def test_prometheus_metrics_endpoint():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "alert_generation_total" in response.text
