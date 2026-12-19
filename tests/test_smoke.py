from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_endpoint_returns_ok():
    """App imports, boots, and answers /health.

    This is the same route the container HEALTHCHECK polls, so a green
    test here and a green healthcheck mean the same thing.
    """
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
