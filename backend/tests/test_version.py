def test_public_version_endpoint_returns_build_metadata(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "v1.2.3")
    monkeypatch.setenv("APP_COMMIT", "a1b2c3d4e5f6")
    monkeypatch.setenv("APP_BUILD_DATE", "2026-11-25T06:00:00Z")

    response = client.get("/api/v1/version")

    assert response.status_code == 200
    assert response.json() == {
        "version": "v1.2.3",
        "commit": "a1b2c3d4e5f6",
        "built_at": "2026-11-25T06:00:00Z",
    }


def test_public_version_endpoint_accepts_trailing_slash(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "v1.2.3")
    monkeypatch.setenv("APP_COMMIT", "a1b2c3d4e5f6")
    monkeypatch.setenv("APP_BUILD_DATE", "2026-11-25T06:00:00Z")

    response = client.get("/api/v1/version/")

    assert response.status_code == 200
    assert response.json() == {
        "version": "v1.2.3",
        "commit": "a1b2c3d4e5f6",
        "built_at": "2026-11-25T06:00:00Z",
    }


def test_public_version_endpoint_falls_back_to_git_metadata(client, monkeypatch):
    from app.api import version as version_api

    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.delenv("APP_COMMIT", raising=False)
    monkeypatch.delenv("APP_BUILD_DATE", raising=False)
    monkeypatch.setattr(version_api, "_git_metadata", lambda: {
        "version": "dev-a1b2c3d4e5f6",
        "commit": "a1b2c3d4e5f6",
    })

    response = client.get("/api/v1/version")

    assert response.status_code == 200
    assert response.json() == {
        "version": "dev-a1b2c3d4e5f6",
        "commit": "a1b2c3d4e5f6",
        "built_at": None,
    }