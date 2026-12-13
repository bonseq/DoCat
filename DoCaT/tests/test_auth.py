import secrets

import pytest

from app.database import connect
from app.main import create_app
from app.security import digest, password_matches


def test_register_login_and_hashes(client, owner, app):
    user = owner()
    assert client.get("/api/auth/me", headers=user["headers"]).json() == {"id": user["id"], "email": user["email"]}
    with connect(app.state.settings.database) as db:
        stored = db.execute("SELECT * FROM users").fetchone()
        session = db.execute("SELECT * FROM sessions").fetchone()
    assert stored["password_hash"] != user["password"]
    assert stored["password_hash"].startswith("$argon2id$")
    assert password_matches(stored["password_hash"], user["password"])
    assert session["token_hash"] == digest(user["token"])
    assert session["token_hash"] != user["token"]


def test_email_case_and_duplicate(client, owner):
    user = owner()
    body = {"email": user["email"].upper(), "password": user["password"]}
    assert client.post("/api/auth/register", json=body).status_code == 409
    assert client.post("/api/auth/login", json=body).status_code == 200


@pytest.mark.parametrize("body", [{}, {"email": "bad", "password": "short"},
    {"email": "a@example.com", "password": "short"},
    {"email": "a@example.com", "password": 123456789012},
    {"email": "a@example.com", "password": "x" * 129},
    {"email": "a@example.com", "password": "x" * 16, "role": "admin"}])
def test_invalid_registration(client, body):
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 400 and "error" in response.json()
    assert "password" not in response.json()  # El cuerpo enviado no se devuelve.


def test_wrong_credentials_generic(client, owner):
    user = owner()
    wrong = secrets.token_urlsafe(20)
    for email in [user["email"], "absent@example.com"]:
        response = client.post("/api/auth/login", json={"email": email, "password": wrong})
        assert response.status_code == 401
        assert response.json() == {"error": "Email o contraseña incorrectos"}
        assert wrong not in response.text


@pytest.mark.parametrize("header", [None, "Bearer invalid", "Basic abc", "Bearer " + "!" * 40])
def test_invalid_session(client, header):
    response = client.get("/api/auth/me", headers={"Authorization": header} if header else {})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_logout_revokes_token(client, owner):
    user = owner()
    response = client.post("/api/auth/logout", headers=user["headers"])
    assert response.status_code == 204 and response.content == b""
    assert client.get("/api/pets", headers=user["headers"]).status_code == 401


def test_expiry(client, owner, clock):
    user = owner()
    clock["now"] += 3600
    assert client.get("/api/auth/me", headers=user["headers"]).status_code == 401


def test_login_limit_and_expiration(client, owner, clock):
    user = owner()
    for _ in range(9):
        assert client.post("/api/auth/login", json={"email": user["email"], "password": "x" * 16}).status_code == 401
    response = client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]})
    assert response.status_code == 429 and int(response.headers["retry-after"]) == 900
    clock["now"] += 901
    assert client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]}).status_code == 200


def test_session_survives_new_application(client, owner, app, clock):
    from fastapi.testclient import TestClient
    user = owner()
    restarted = create_app(app.state.settings, clock=lambda: clock["now"])
    with TestClient(restarted) as other:
        assert other.get("/api/auth/me", headers=user["headers"]).json()["email"] == user["email"]
