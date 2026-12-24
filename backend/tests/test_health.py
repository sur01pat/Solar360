from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": "0.1.0",
        "environment": "local",
    }


def test_health_endpoint_has_request_id():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert "X-Request-ID" in response.headers

def test_global_exception_handler():
    def trigger_error():
        raise RuntimeError("Test exception")

    app.add_api_route(
        "/test-error",
        trigger_error,
        methods=["GET"],
    )

    test_client = TestClient(
        app,
        raise_server_exceptions=False,
    )

    response = test_client.get("/test-error")

    assert response.status_code == 500

    body = response.json()["error"]

    assert body["code"] == "INTERNAL_SERVER_ERROR"
    assert body["message"] == "An unexpected error occurred."
    assert body["request_id"]
    assert body["details"] == {}
    assert "Traceback" not in response.text
