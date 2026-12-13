from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import create_app


def test_crud(client, owner, pet_body):
    user = owner()
    r = client.post("/api/pets", json=pet_body, headers=user["headers"])
    assert r.status_code == 201
    pet = r.json(); assert "owner_id" not in pet
    path = f"/api/pets/{pet['id']}"
    assert client.get(path, headers=user["headers"]).json() == pet
    assert client.get("/api/pets", headers=user["headers"]).json() == [pet]
    r = client.patch(path, json={"status": "perdido"}, headers=user["headers"])
    assert r.status_code == 200 and r.json()["status"] == "perdido"
    assert r.json()["name"] == pet["name"]
    assert client.delete(path, headers=user["headers"]).content == b""
    assert client.get(path, headers=user["headers"]).status_code == 404


@pytest.mark.parametrize("operation", ["read", "edit", "delete", "report"])
def test_owner_isolation(client, pet, owner, operation):
    _, data = pet; stranger = owner(); path = f"/api/pets/{data['id']}"
    if operation == "read": r = client.get(path, headers=stranger["headers"])
    elif operation == "edit": r = client.patch(path, json={"name": "Changed"}, headers=stranger["headers"])
    elif operation == "delete": r = client.delete(path, headers=stranger["headers"])
    else: r = client.get(path + "/report.pdf", headers=stranger["headers"])
    assert r.status_code == 404
    assert client.get("/api/pets", headers=stranger["headers"]).json() == []


@pytest.mark.parametrize("method,path,body", [("GET", "/api/pets", None),
    ("POST", "/api/pets", {}), ("GET", "/api/pets/{id}", None),
    ("PATCH", "/api/pets/{id}", {"name": "Otra"}), ("DELETE", "/api/pets/{id}", None),
    ("GET", "/api/pets/{id}/report.pdf", None)])
def test_private_requires_auth(client, pet, method, path, body):
    path = path.replace("{id}", pet[1]["id"])
    r = client.request(method, path, **({"json": body} if body is not None else {}))
    assert r.status_code == 401


@pytest.mark.parametrize("change", [{"name": ""}, {"name": " "}, {"name": 8},
    {"phone": "351000"}, {"phone": "javascript:alert(1)"}, {"public_consent": False},
    {"public_consent": 1}, {"public_consent": None}, {"owner_id": 2},
    {"photo": "../../etc/passwd"}, {"status": "otro"}, {"medical_notes": "x" * 1001},
    {"alternate_name": "Sin teléfono"}, {"alternate_phone": "+12025550124"}])
def test_invalid_creation(client, owner, pet_body, change):
    user = owner()
    r = client.post("/api/pets", json=pet_body | change, headers=user["headers"])
    assert r.status_code == 400
    assert client.get("/api/pets", headers=user["headers"]).json() == []


def test_explicit_consent_required(client, owner, pet_body):
    user = owner(); pet_body.pop("public_consent")
    assert client.post("/api/pets", json=pet_body, headers=user["headers"]).status_code == 400


@pytest.mark.parametrize("body", [{}, {"name": None}, {"status": None}, {"owner_id": 1},
    {"alternate_name": "Falta teléfono"}, {"id": str(uuid4())}, {"name": "Correcto", "phone": "incorrecto"}])
def test_invalid_updates_are_atomic(client, pet, body):
    user, data = pet; path = f"/api/pets/{data['id']}"
    assert client.patch(path, json=body, headers=user["headers"]).status_code == 400
    assert client.get(path, headers=user["headers"]).json() == data


def test_alternate_contact_can_be_removed(client, pet):
    user, data = pet; path = f"/api/pets/{data['id']}"
    body = {"alternate_name": "Otro contacto", "alternate_phone": "+12025550124"}
    assert client.patch(path, json=body, headers=user["headers"]).status_code == 200
    assert client.patch(path, json={"alternate_phone": None}, headers=user["headers"]).status_code == 400
    r = client.patch(path, json={"alternate_phone": None, "alternate_name": None}, headers=user["headers"])
    assert r.status_code == 200 and r.json()["alternate_phone"] is None


def test_persistence(client, app, pet, clock):
    user, data = pet
    with TestClient(create_app(app.state.settings, clock=lambda: clock["now"])) as restarted:
        assert restarted.get(f"/api/pets/{data['id']}", headers=user["headers"]).json() == data


def test_pdf_contains_current_data_and_no_secrets(client, pet, tag):
    user, data = pet
    client.patch(f"/api/pets/{data['id']}", json={"name": "Ámbar & <amiga>", "status": "perdido"}, headers=user["headers"])
    r = client.get(f"/api/pets/{data['id']}/report.pdf", headers=user["headers"])
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["content-type"] == "application/pdf"
    assert "attachment" in r.headers["content-disposition"]
    reader = PdfReader(BytesIO(r.content))
    text = "\n".join(p.extract_text() for p in reader.pages)
    assert "Ámbar & <amiga>" in text and "perdido" in text and data["phone"] in text
    assert len(reader.pages[0].images) == 1
    for secret in [user["password"], user["token"], user["email"], tag["code"]]:
        assert secret not in text


def test_long_pdf_text(client, pet):
    user, data = pet
    r = client.patch(f"/api/pets/{data['id']}", json={"medical_notes": "Cuidados & dieta. " * 55,
                     "behavior_notes": "Acercarse con calma. " * 45}, headers=user["headers"])
    assert r.status_code == 200
    r = client.get(f"/api/pets/{data['id']}/report.pdf", headers=user["headers"])
    assert r.status_code == 200
    assert "calma" in " ".join(p.extract_text() for p in PdfReader(BytesIO(r.content)).pages)
