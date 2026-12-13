"""Prueba opcional de interfaz. Usa una base temporal y apaga su servidor al salir."""
import os
import secrets
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="docat-browser-") as directory:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = os.environ | {"DOCAT_DB_PATH": str(Path(directory) / "test.db"),
                            "DOCAT_DEMO_EMAIL": "dueno@example.com",
                            "DOCAT_DEMO_PASSWORD": secrets.token_urlsafe(24),
                            "DOCAT_DEMO_ACTIVATION_CODE": secrets.token_urlsafe(24)}
        python = str(ROOT / ".venv/bin/python")
        seeded = subprocess.run([python, "-m", "app.seed", "demo"], cwd=ROOT, env=env,
                                capture_output=True, text=True, check=True)
        tag = seeded.stdout.splitlines()[0].split(": ", 1)[1]
        server = subprocess.Popen([python, "-m", "uvicorn", "app.main:app", "--port", str(port),
                                   "--no-proxy-headers"], cwd=ROOT, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            base = f"http://127.0.0.1:{port}"
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("El servidor de prueba no pudo arrancar")
                try:
                    with urlopen(base + "/health", timeout=1):
                        break
                except (URLError, TimeoutError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("El servidor no respondió")
            with sync_playwright() as p:
                options = {"headless": True, "args": ["--no-sandbox"]}
                if os.getenv("PLAYWRIGHT_EXECUTABLE"):
                    options["executable_path"] = os.environ["PLAYWRIGHT_EXECUTABLE"]
                with p.chromium.launch(**options) as browser:
                    page = browser.new_page(viewport={"width": 1360, "height": 1000})
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(base + f"/?tag={tag}")
                    page.get_by_label("Email", exact=True).fill(env["DOCAT_DEMO_EMAIL"])
                    page.get_by_label("Contraseña", exact=True).fill(env["DOCAT_DEMO_PASSWORD"])
                    page.get_by_role("button", name="Iniciar sesión", exact=True).click()
                    page.locator("#dashboard").wait_for(state="visible")
                    page.locator(".pet-card").filter(has_text="Luna").wait_for()
                    page.get_by_label("Código privado", exact=True).fill(env["DOCAT_DEMO_ACTIVATION_CODE"])
                    page.get_by_role("button", name="Vincular chapita", exact=True).click()
                    page.get_by_role("link", name="Perfil público", exact=True).wait_for()
                    page.get_by_role("button", name="Editar", exact=True).click()
                    page.get_by_label("Estado", exact=True).select_option("perdido")
                    page.get_by_role("button", name="Guardar mascota", exact=True).click()
                    page.get_by_text("Reportada como perdida", exact=True).wait_for()
                    with page.expect_download() as download:
                        page.get_by_role("button", name="Ficha PDF", exact=True).click()
                    output = ROOT / "output/browser-check"
                    output.mkdir(parents=True, exist_ok=True)
                    download.value.save_as(str(output / "ficha-demo.pdf"))
                    page.get_by_role("button", name="Cerrar sesión", exact=True).click()
                    page.locator("#auth").wait_for(state="visible")
                    page.goto(base + f"/p/{tag}")
                    page.get_by_text("MASCOTA REPORTADA COMO PERDIDA", exact=True).wait_for()
                    assert page.get_by_role("link", name="WhatsApp", exact=True).get_attribute("href").startswith("https://wa.me/")
                    assert page.get_by_role("link", name="Llamar", exact=True).get_attribute("href").startswith("tel:")
                    page.screenshot(path=str(output / "perfil-desktop.png"), full_page=True)
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    page.screenshot(path=str(output / "perfil-mobile.png"), full_page=True)
                    assert not errors, errors
                    # El registro y creación también deben funcionar desde los formularios.
                    page.goto(base)
                    page.get_by_label("Email", exact=True).fill("second@example.com")
                    page.get_by_label("Contraseña", exact=True).fill(secrets.token_urlsafe(24))
                    page.get_by_role("button", name="Crear cuenta", exact=True).click()
                    page.locator("#dashboard").wait_for(state="visible")
                    assert page.locator(".pet-card").count() == 0
                    page.get_by_label("Nombre de la mascota", exact=True).fill("Milo")
                    page.get_by_label("Nombre público de contacto", exact=True).fill("Ejemplo")
                    page.get_by_label("Teléfono internacional", exact=True).fill("+12025550124")
                    page.locator("#public-consent").check()
                    page.get_by_role("button", name="Guardar mascota", exact=True).click()
                    page.locator(".pet-card").filter(has_text="Milo").wait_for()
                    assert page.locator(".pet-card").count() == 1
                    assert not errors, errors
            print("Navegador: login, activación, edición, PDF, logout, perfil móvil y registro/creación aprobados.")
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
