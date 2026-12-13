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
                    output = ROOT / "output/browser-check"
                    output.mkdir(parents=True, exist_ok=True)
                    page.goto(base + f"/?tag={tag}")
                    page.evaluate("document.fonts.ready")
                    page.screenshot(path=str(output / "home-desktop.png"), full_page=True)
                    assert page.locator("html").get_attribute("lang") == "en"
                    page.get_by_label("Email address", exact=True).fill(env["DOCAT_DEMO_EMAIL"])
                    page.get_by_label("Password", exact=True).fill(secrets.token_urlsafe(24))
                    page.get_by_role("button", name="Log in to DoCaT", exact=True).click()
                    page.locator("#auth-form-error").wait_for(state="visible")
                    assert "don’t match" in page.locator("#auth-form-error").inner_text()
                    page.get_by_label("Password", exact=True).fill(env["DOCAT_DEMO_PASSWORD"])
                    page.get_by_role("button", name="Log in to DoCaT", exact=True).click()
                    page.locator("#dashboard").wait_for(state="visible")
                    page.locator(".pet-card").filter(has_text="Luna").wait_for()
                    # Arriving through an unclaimed tag opens the correct activation dialog.
                    page.locator("#activation-dialog").wait_for(state="visible")
                    page.get_by_label("Private activation code", exact=True).fill(secrets.token_urlsafe(24))
                    page.get_by_role("button", name="Activate tag", exact=True).click()
                    page.locator("#activation-form-error").wait_for(state="visible")
                    assert "doesn’t match" in page.locator("#activation-form-error").inner_text()
                    page.get_by_label("Private activation code", exact=True).fill(env["DOCAT_DEMO_ACTIVATION_CODE"])
                    page.get_by_role("button", name="Activate tag", exact=True).click()
                    page.locator("#activation-dialog").wait_for(state="hidden")
                    page.get_by_role("link", name="View public profile", exact=True).wait_for()
                    page.get_by_role("button", name="Edit", exact=True).click()
                    page.get_by_label("Status", exact=True).select_option("perdido")
                    page.screenshot(path=str(output / "pet-editor.png"), full_page=True)
                    page.get_by_role("button", name="Save pet", exact=True).click()
                    page.locator("#pet-dialog").wait_for(state="hidden")
                    page.get_by_text("Reported missing", exact=True).wait_for()
                    page.screenshot(path=str(output / "dashboard-desktop.png"), full_page=True)
                    with page.expect_download() as download:
                        page.get_by_role("button", name="Pet sheet", exact=True).click()
                    download.value.save_as(str(output / "ficha-demo.pdf"))
                    page.get_by_role("button", name="Log out", exact=True).click()
                    page.locator("#auth").wait_for(state="visible")
                    page.goto(base + f"/p/{tag}")
                    page.get_by_text("Reported missing", exact=True).wait_for()
                    assert page.get_by_role("link", name="WhatsApp", exact=True).get_attribute("href").startswith("https://wa.me/")
                    assert page.get_by_role("link", name="Call", exact=True).get_attribute("href").startswith("tel:")
                    page.screenshot(path=str(output / "perfil-desktop.png"), full_page=True)
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    page.screenshot(path=str(output / "perfil-mobile.png"), full_page=True)
                    assert not errors, errors
                    page.goto(base)
                    page.evaluate("document.fonts.ready")
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    page.screenshot(path=str(output / "home-mobile.png"), full_page=True)
                    page.get_by_role("button", name="Create account", exact=True).click()
                    page.get_by_label("Email address", exact=True).fill("second@example.com")
                    page.get_by_label("Password", exact=True).fill(secrets.token_urlsafe(24))
                    page.get_by_role("button", name="Create my account", exact=True).click()
                    page.locator("#dashboard").wait_for(state="visible")
                    page.screenshot(path=str(output / "empty-mobile.png"), full_page=True)
                    assert page.locator(".pet-card").count() == 0
                    page.get_by_role("button", name="Add your first pet", exact=True).click()
                    page.get_by_label("Pet’s name", exact=True).fill("Milo")
                    page.get_by_label("Public contact name", exact=True).fill("Demo owner")
                    page.get_by_label("International phone number", exact=True).fill("+12025550124")
                    page.get_by_label("Demo portrait", exact=True).select_option("cat")
                    page.locator("#public-consent").check()
                    page.screenshot(path=str(output / "pet-editor-mobile.png"), full_page=True)
                    page.get_by_role("button", name="Save pet", exact=True).click()
                    page.locator("#pet-dialog").wait_for(state="hidden")
                    page.locator(".pet-card").filter(has_text="Milo").wait_for()
                    assert page.locator(".pet-card").count() == 1
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    page.screenshot(path=str(output / "dashboard-mobile.png"), full_page=True)
                    # Native dialogs support Escape and destructive actions require confirmation.
                    page.get_by_role("button", name="Edit", exact=True).click()
                    page.keyboard.press("Escape")
                    page.locator("#pet-dialog").wait_for(state="hidden")
                    page.get_by_role("button", name="Remove Milo’s profile", exact=True).click()
                    page.get_by_role("button", name="Keep profile", exact=True).click()
                    assert page.locator(".pet-card").count() == 1
                    page.get_by_role("button", name="Remove Milo’s profile", exact=True).click()
                    page.get_by_role("button", name="Remove profile", exact=True).click()
                    page.locator("#delete-dialog").wait_for(state="hidden")
                    assert page.locator(".pet-card").count() == 0
                    page.goto(base + "/p/not-a-uuid")
                    assert "doesn’t look right" in page.locator("h1").inner_text()
                    assert not errors, errors
            print("Browser: English UI, errors, login, activation, edit, PDF, registration, removal, desktop and mobile passed.")
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
