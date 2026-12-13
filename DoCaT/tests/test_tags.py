import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.database import connect
from app.main import create_app
from app.schemas import Activation
from app.seed import provision_tag
from app.services import activate_tag


def activate(client, user, pet, tag):
    return client.post(f"/api/tags/{tag['id']}/activate", json={"pet_id": pet["id"], "code": tag["code"]}, headers=user["headers"])


def test_new_tag_has_no_personal_data(client, tag):
    assert client.get(f"/api/public/tags/{tag['id']}").json() == {"state": "new", "pet": None}
    r = client.get(f"/p/{tag['id']}")
    assert r.status_code == 200 and "todavía no está activada" in r.text
    assert tag["code"] not in r.text


def test_activation_public_data_and_contacts(client, pet, tag, app):
    user, data = pet
    assert activate(client, user, data, tag).status_code == 200
    public = client.get(f"/api/public/tags/{tag['id']}").json()
    assert public["state"] == "active" and public["pet"]["name"] == data["name"]
    assert public["pet"]["links"]["call"] == "tel:" + data["phone"]
    url = urlparse(public["pet"]["links"]["whatsapp"])
    assert url.netloc == "wa.me" and url.path == "/" + data["phone"][1:]
    assert data["name"] in parse_qs(url.query)["text"][0]
    for secret in [user["email"], user["password"], tag["code"], user["token"], data["id"]]:
        assert secret not in str(public)
    assert "owner_id" not in str(public) and "activation_hash" not in str(public)
    with connect(app.state.settings.database) as db:
        assert db.execute("SELECT activation_hash FROM tags").fetchone()[0] is None


def test_wrong_code_does_not_change_anything(client, pet, tag, app):
    user, data = pet
    wrong = tag | {"code": secrets.token_urlsafe(24)}
    r = activate(client, user, data, wrong)
    assert r.status_code == 400 and wrong["code"] not in r.text
    assert client.get(f"/api/public/tags/{tag['id']}").json()["state"] == "new"
    with connect(app.state.settings.database) as db:
        row = db.execute("SELECT * FROM tags").fetchone()
        assert row["pet_id"] is None and row["activation_hash"] != tag["code"]


def test_cannot_activate_for_someone_elses_pet(client, pet, tag, owner):
    _, data = pet; stranger = owner()
    assert activate(client, stranger, data, tag).status_code == 404
    assert client.get(f"/api/public/tags/{tag['id']}").json()["state"] == "new"


def test_activation_requires_login(client, tag, pet):
    r = client.post(f"/api/tags/{tag['id']}/activate", json={"pet_id": pet[1]["id"], "code": tag["code"]})
    assert r.status_code == 401


def test_activation_cannot_be_reused(client, pet, tag):
    user, data = pet
    assert activate(client, user, data, tag).status_code == 200
    assert activate(client, user, data, tag).status_code == 409


def test_one_tag_per_pet_and_conflict_keeps_code(client, pet, tag, app):
    user, data = pet
    assert activate(client, user, data, tag).status_code == 200
    other = {"code": secrets.token_urlsafe(24)}
    other["id"] = provision_tag(app.state.settings.database, other["code"])
    assert activate(client, user, data, other).status_code == 409
    with connect(app.state.settings.database) as db:
        row = db.execute("SELECT * FROM tags WHERE public_id=?", (other["id"],)).fetchone()
        assert row["state"] == "new" and row["activation_hash"] is not None


def test_deletion_revokes_tag_permanently(client, pet, tag, pet_body):
    user, data = pet
    assert activate(client, user, data, tag).status_code == 200
    assert client.delete(f"/api/pets/{data['id']}", headers=user["headers"]).status_code == 204
    assert client.get(f"/api/public/tags/{tag['id']}").status_code == 404
    assert client.get(f"/p/{tag['id']}").status_code == 404
    new = client.post("/api/pets", json=pet_body, headers=user["headers"]).json()
    assert activate(client, user, new, tag).status_code == 409


def test_public_updates_and_html_escape(client, pet, tag):
    user, data = pet
    assert activate(client, user, data, tag).status_code == 200
    name = '<script>alert("x")</script>'
    client.patch(f"/api/pets/{data['id']}", json={"name": name, "status": "perdido"}, headers=user["headers"])
    r = client.get(f"/p/{tag['id']}")
    assert r.status_code == 200 and "MASCOTA REPORTADA COMO PERDIDA" in r.text
    assert name not in r.text and "&lt;script&gt;" in r.text
    assert client.get(f"/api/public/tags/{tag['id']}").json()["pet"]["name"] == name


def test_rate_limit_survives_restart_and_then_expires(client, pet, tag, app, clock):
    user, data = pet
    wrong = tag | {"code": secrets.token_urlsafe(24)}
    for _ in range(5): assert activate(client, user, data, wrong).status_code == 400
    with TestClient(create_app(app.state.settings, clock=lambda: clock["now"])) as restarted:
        r = activate(restarted, user, data, tag)
        assert r.status_code == 429 and int(r.headers["retry-after"]) == 300
        clock["now"] += 301
        assert activate(restarted, user, data, tag).status_code == 200


def test_concurrent_activation_has_single_winner(client, owner, pet_body, tag, app):
    first, second = owner(), owner()
    pets = [client.post("/api/pets", json=pet_body, headers=u["headers"]).json() for u in (first, second)]
    gate = Barrier(2)
    def attempt(pair):
        user, data = pair; gate.wait()
        try:
            activate_tag(app.state.settings.database, user["id"], tag["id"], Activation(pet_id=data["id"], code=tag["code"]))
            return 200
        except HTTPException as exc:
            return exc.status_code
    with ThreadPoolExecutor(max_workers=2) as executor:
        result = list(executor.map(attempt, zip((first, second), pets)))
    assert sorted(result) == [200, 409]
    with connect(app.state.settings.database) as db:
        row = db.execute("SELECT * FROM tags").fetchone()
        assert row["pet_id"] in {p["id"] for p in pets} and row["activation_hash"] is None


@pytest.mark.parametrize("url", ["/p/" + str(uuid4()), "/api/public/tags/" + str(uuid4())])
def test_unknown_tag(client, url):
    assert client.get(url).status_code == 404
