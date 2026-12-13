"""Prueba de procesos reales: arranque documentado, HTTP y reinicio, sin dejar servicios."""
import os
import secrets
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def running(env, base):
    process = subprocess.Popen(["bash", "run.sh"], cwd=ROOT, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Falló el comando de arranque documentado")
            try:
                if httpx.get(base + "/health", timeout=1).status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("El servidor no respondió")
        yield
    finally:
        process.terminate()
        process.wait(timeout=10)


def main():
    with tempfile.TemporaryDirectory(prefix="docat-http-") as directory:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
        code = secrets.token_urlsafe(24); password = secrets.token_urlsafe(24)
        tag = str(uuid4()); base = f"http://127.0.0.1:{port}"
        env = os.environ | {"DOCAT_DB_PATH": str(Path(directory) / "test.db"),
                            "DOCAT_PORT": str(port), "DOCAT_TAG_UUID": tag,
                            "DOCAT_TAG_ACTIVATION_CODE": code}
        subprocess.run([str(ROOT / ".venv/bin/python"), "-m", "app.seed", "tag"],
                       cwd=ROOT, env=env, capture_output=True, check=True)
        with running(env, base), httpx.Client(base_url=base, timeout=10) as client:
            credentials = {"email": "http-demo@example.com", "password": password}
            assert client.post("/api/auth/register", json=credentials).status_code == 201
            r = client.post("/api/auth/login", json=credentials); assert r.status_code == 200
            token = r.json()["access_token"]
            client.headers["Authorization"] = "Bearer " + token
            r = client.post("/api/pets", json={"name": "Luna HTTP", "contact_name": "Demo",
                            "phone": "+12025550123", "public_consent": True})
            assert r.status_code == 201; pet = r.json()
            path = f"/api/pets/{pet['id']}"
            r = client.post(f"/api/tags/{tag}/activate", json={"pet_id": pet["id"], "code": code})
            assert r.status_code == 200
            assert client.patch(path, json={"status": "perdido"}).status_code == 200
        with running(env, base), httpx.Client(base_url=base, timeout=10) as client:
            client.headers["Authorization"] = "Bearer " + token
            assert client.get(path).json()["status"] == "perdido"
            assert client.post(f"/api/tags/{tag}/activate", json={"pet_id": pet["id"], "code": code}).status_code == 409
            r = client.get(path + "/report.pdf")
            assert r.status_code == 200 and r.content.startswith(b"%PDF")
            output = ROOT / "output/http-check"; output.mkdir(parents=True, exist_ok=True)
            (output / "ficha.pdf").write_bytes(r.content)
            assert client.delete(path).status_code == 204
            assert client.get(f"/p/{tag}").status_code == 404
            assert client.post("/api/auth/logout").status_code == 204
            assert client.get("/api/pets").status_code == 401
        print("HTTP real: arranque, CRUD, activación, sesión y datos tras reinicio, PDF y logout aprobados.")
        print("Los procesos y bases temporales de prueba fueron cerrados.")


if __name__ == "__main__":
    main()
