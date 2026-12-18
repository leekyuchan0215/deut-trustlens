def test_health_demo_sqlite(client):
    # Act
    response = client.get("/api/v1/health")

    # Assert
    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "ok"
    assert body["service"] == "TrustLens API"
    assert body["use_mock"] is True
    assert body["database_connected"] is True
    assert body["pgvector_enabled"] is False

def test_health_database_disconnected(client, monkeypatch):
    from app.routers import health

    # Arrange
    monkeypatch.setattr(
        health,
        "check_db_connected",
        lambda db: False,
    )

    # Act
    response = client.get("/api/v1/health")

    # Assert
    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "degraded"
    assert body["database_connected"] is False
    assert body["pgvector_enabled"] is False