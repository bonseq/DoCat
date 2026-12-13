import secrets

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.seed import provision_tag


@pytest.fixture
def clock():
    return {"now": 1800000000.0}


@pytest.fixture
def app(tmp_path, clock):
    return create_app(Settings(tmp_path / "test.db", 3600), clock=lambda: clock["now"])


@pytest.fixture
def client(app):
    with TestClient(app) as session:
        yield session


@pytest.fixture
def owner(client):
    count = 0

    def create():
        nonlocal count
        count += 1
        email = f"owner{count}@example.com"
        password = secrets.token_urlsafe(20)
        response = client.post("/api/auth/register", json={"email": email, "password": password})
        assert response.status_code == 201, response.text
        user_id = response.json()["id"]
        response = client.post("/api/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        return {"email": email, "password": password, "id": user_id, "token": token,
                "headers": {"Authorization": f"Bearer {token}"}}

    return create


@pytest.fixture
def pet_body():
    return {"name": "Luna", "contact_name": "Contacto de ejemplo", "phone": "+12025550123",
            "public_consent": True, "medical_notes": "Cuidados ficticios", "area": "Barrio de ejemplo"}


@pytest.fixture
def pet(client, owner, pet_body):
    user = owner()
    response = client.post("/api/pets", json=pet_body, headers=user["headers"])
    assert response.status_code == 201, response.text
    return user, response.json()


@pytest.fixture
def tag(app):
    code = secrets.token_urlsafe(24)
    public_id = provision_tag(app.state.settings.database, code)
    return {"id": public_id, "code": code}
