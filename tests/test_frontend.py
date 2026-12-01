import pytest
from fastapi.testclient import TestClient

from app.main import FRONTEND_DIST, app


@pytest.mark.skipif(not FRONTEND_DIST.is_dir(), reason="frontend not built")
def test_frontend_served() -> None:
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert '<div id="root">' in response.text


@pytest.mark.skipif(not FRONTEND_DIST.is_dir(), reason="frontend not built")
def test_client_side_route_falls_back_to_index() -> None:
    client = TestClient(app)
    response = client.get("/patients/1")
    assert response.status_code == 200
    assert '<div id="root">' in response.text
    assert client.get("/api/v1/nope").status_code == 404
