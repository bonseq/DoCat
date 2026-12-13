import secrets

from app.database import connect


def test_register_limit_ignores_spoofed_forwarding_headers(client):
    for n in range(10):
        response = client.post("/api/auth/register", json={"email": f"rate{n}@example.com", "password": secrets.token_urlsafe(20)},
                               headers={"X-Forwarded-For": f"192.0.2.{n}"})
        assert response.status_code == 201
    response = client.post("/api/auth/register", json={"email": "extra@example.com", "password": secrets.token_urlsafe(20)},
                           headers={"X-Forwarded-For": "198.51.100.1"})
    assert response.status_code == 429


def test_activation_ip_limit_covers_multiple_users(client, owner, pet_body, tag, app):
    # Prellenar solo el límite de IP permite comprobar el borde sin 20 hashes de login.
    from app.security import limit
    user = owner()
    pet = client.post("/api/pets", json=pet_body, headers=user["headers"]).json()
    for _ in range(20):
        limit(app.state.settings.database, "activate-ip", "testclient", app.state.clock(), maximum=20, window=300)
    response = client.post(f"/api/tags/{tag['id']}/activate", headers=user["headers"],
                           json={"pet_id": pet["id"], "code": tag["code"]})
    assert response.status_code == 429
    with connect(app.state.settings.database) as db:
        assert db.execute("SELECT state FROM tags").fetchone()[0] == "new"
