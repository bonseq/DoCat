import secrets

import pytest

from app.database import connect
from app.seed import DEMO_PET, provision_tag, seed_demo
from app.security import digest


def test_home_assets_and_health(client):
    assert client.get("/health").json() == {"status": "ok", "name": "DoCaT"}
    r = client.get("/")
    assert r.status_code == 200 and "Good to see you." in r.text
    assert '<html lang="en">' in r.text
    assert client.get("/assets/docat-logo-original.png").status_code == 200
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert client.get("/assets/dog.png").status_code == 200
    assert client.get("/assets/cat.png").status_code == 200


def test_openapi_matches_runtime(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    for path in schema["paths"].values():
        for op in path.values():
            assert "422" not in op["responses"]
            assert op.get("description") or op.get("summary")
    assert "201" in schema["paths"]["/api/pets"]["post"]["responses"]
    assert "204" in schema["paths"]["/api/pets/{pet_id}"]["delete"]["responses"]
    assert "application/pdf" in schema["paths"]["/api/pets/{pet_id}/report.pdf"]["get"]["responses"]["200"]["content"]


@pytest.mark.parametrize("path", ["/p/not-a-uuid", "/api/public/tags/not-a-uuid", "/api/auth/me"])
def test_errors_have_json_message(client, path):
    r = client.get(path)
    assert r.status_code in (400, 401)
    if path.startswith("/p/"):
        assert '<html lang="en">' in r.text and "tag link" in r.text
    else:
        assert isinstance(r.json()["error"], str)


def test_malformed_json(client):
    r = client.post("/api/auth/register", content="{", headers={"Content-Type": "application/json"})
    assert r.status_code == 400


def test_tag_provision_is_idempotent_and_rejects_overwrite(app, client, tag):
    assert provision_tag(app.state.settings.database, tag["code"], tag["id"]) == tag["id"]
    with pytest.raises(ValueError):
        provision_tag(app.state.settings.database, secrets.token_urlsafe(24), tag["id"])
    with connect(app.state.settings.database) as db:
        assert db.execute("SELECT activation_hash FROM tags").fetchone()[0] == digest(tag["code"])


def test_demo_idempotence_and_no_reactivation(app, client, monkeypatch):
    password = secrets.token_urlsafe(20); code = secrets.token_urlsafe(24)
    monkeypatch.setenv("DOCAT_DEMO_PASSWORD", password)
    monkeypatch.setenv("DOCAT_DEMO_ACTIVATION_CODE", code)
    tag = seed_demo(app.state.settings)
    assert seed_demo(app.state.settings) == tag
    login = client.post("/api/auth/login", json={"email": "dueno@example.com", "password": password}).json()
    headers = {"Authorization": "Bearer " + login["access_token"]}
    assert len(client.get("/api/pets", headers=headers).json()) == 1
    assert client.post(f"/api/tags/{tag}/activate", json={"pet_id": DEMO_PET, "code": code}, headers=headers).status_code == 200
    seed_demo(app.state.settings)
    assert client.get(f"/api/public/tags/{tag}").json()["state"] == "active"
    client.delete(f"/api/pets/{DEMO_PET}", headers=headers)
    seed_demo(app.state.settings)
    assert client.get(f"/p/{tag}").status_code == 404
    assert client.get("/api/pets", headers=headers).json() == []


def test_failed_seed_rolls_back(app, client, monkeypatch):
    monkeypatch.setenv("DOCAT_DEMO_PASSWORD", secrets.token_urlsafe(20))
    monkeypatch.setenv("DOCAT_DEMO_ACTIVATION_CODE", secrets.token_urlsafe(24))
    seed_demo(app.state.settings)
    monkeypatch.setenv("DOCAT_DEMO_EMAIL", "another@example.com")
    monkeypatch.setenv("DOCAT_DEMO_ACTIVATION_CODE", secrets.token_urlsafe(24))
    with pytest.raises(ValueError): seed_demo(app.state.settings)
    with connect(app.state.settings.database) as db:
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
