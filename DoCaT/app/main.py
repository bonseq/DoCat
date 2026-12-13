"""Crear la aplicación no abre conexiones: la base se inicializa al arrancar."""
import re
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import UUID4, ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import ROOT, Settings
from .database import connect, initialize
from .reporting import build_report
from .schemas import (Activation, Credentials, ErrorOut, PetChanges, PetCreate,
                      PetOut, PublicProfile, TokenOut, UserOut)
from .security import DUMMY_HASH, digest, limit, password_matches, passwords
from . import services

bearer = HTTPBearer(auto_error=False)
templates = Jinja2Templates(directory=str(ROOT / "templates"))


def create_app(settings=None, *, clock=time.time):
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        initialize(settings.database)
        yield

    app = FastAPI(title="DoCaT", version="0.1.0", lifespan=lifespan,
                  description="Identificación NFC de mascotas y gestión privada de perfiles.",
                  responses={400: {"model": ErrorOut}, 401: {"model": ErrorOut},
                             404: {"model": ErrorOut}, 409: {"model": ErrorOut},
                             429: {"model": ErrorOut}})
    app.state.settings = settings
    app.state.clock = clock
    app.mount("/assets", StaticFiles(directory=str(ROOT / "assets")), name="assets")

    @app.middleware("http")
    async def response_headers(request, call_next):
        response = await call_next(request)
        # Perfiles, credenciales y PDF no deben quedar en cachés compartidas.
        if not request.url.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path == "/" or request.url.path.startswith("/p/"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
            )
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, exc):
        if request.url.path.startswith("/p/") and exc.status_code in (400, 404):
            return templates.TemplateResponse(request=request, name="error.html",
                                              context={"code": exc.status_code}, status_code=exc.status_code)
        return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def input_error(request, exc):
        if request.url.path.startswith("/p/"):
            return templates.TemplateResponse(request=request, name="error.html",
                                              context={"code": 400}, status_code=400)
        return JSONResponse({"error": "Datos inválidos: " + exc.errors()[0]["msg"]}, status_code=400)

    @app.exception_handler(ValidationError)
    async def business_validation_error(request, exc):
        return JSONResponse({"error": "Datos inválidos: " + exc.errors()[0]["msg"]}, status_code=400)

    def openapi():
        if app.openapi_schema is None:
            schema = get_openapi(title=app.title, version=app.version,
                                 description=app.description, routes=app.routes)
            for path in schema["paths"].values():
                for op in path.values():
                    op.get("responses", {}).pop("422", None)
            app.openapi_schema = schema
        return app.openapi_schema
    app.openapi = openapi

    def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        unauthorized = HTTPException(401, "Iniciá sesión nuevamente", headers={"WWW-Authenticate": "Bearer"})
        if credentials is None or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", credentials.credentials):
            raise unauthorized
        with connect(settings.database) as db:
            row = db.execute("""SELECT u.id,u.email FROM users u JOIN sessions s ON u.id=s.user_id
                             WHERE s.token_hash=? AND s.expires_at>?""",
                             (digest(credentials.credentials), clock())).fetchone()
        if row is None:
            raise unauthorized
        return UserOut(**dict(row))

    def ip(request):
        # No confiar en cabeceras X-Forwarded-For enviadas por el cliente.
        return request.client.host if request.client else "unknown"

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home(request: Request):
        return templates.TemplateResponse(request=request, name="home.html", context={})

    @app.get("/health", tags=["Sistema"], summary="Estado del servidor")
    def health():
        with connect(settings.database) as db:
            db.execute("SELECT 1")
        return {"status": "ok", "name": "DoCaT"}

    @app.post("/api/auth/register", status_code=201, response_model=UserOut, tags=["Cuentas"])
    def register(body: Credentials, request: Request):
        """Crear una cuenta de dueño; la contraseña se almacena con Argon2id."""
        limit(settings.database, "register", ip(request), clock(), maximum=10, window=900)
        encoded = passwords.hash(body.password)
        try:
            with connect(settings.database, write=True) as db:
                cursor = db.execute("INSERT INTO users(email,password_hash) VALUES (?,?)", (str(body.email), encoded))
                return {"id": cursor.lastrowid, "email": str(body.email)}
        except sqlite3.IntegrityError:
            raise HTTPException(409, "No se pudo registrar esa cuenta") from None

    @app.post("/api/auth/login", response_model=TokenOut, tags=["Cuentas"])
    def login(body: Credentials, request: Request):
        """Iniciar sesión. En Swagger: copiar access_token y pegarlo en Authorize."""
        limit(settings.database, "login", ip(request), clock(), maximum=10, window=900)
        with connect(settings.database) as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (str(body.email),)).fetchone()
        valid = password_matches(user["password_hash"] if user else DUMMY_HASH, body.password)
        if not valid or user is None:
            raise HTTPException(401, "Email o contraseña incorrectos", headers={"WWW-Authenticate": "Bearer"})
        token = secrets.token_urlsafe(32)
        with connect(settings.database, write=True) as db:
            db.execute("DELETE FROM sessions WHERE expires_at<=?", (clock(),))
            db.execute("INSERT INTO sessions VALUES (?,?,?)",
                       (digest(token), user["id"], clock() + settings.session_seconds))
            if passwords.check_needs_rehash(user["password_hash"]):
                db.execute("UPDATE users SET password_hash=? WHERE id=?", (passwords.hash(body.password), user["id"]))
        return {"access_token": token, "expires_in": settings.session_seconds}

    @app.get("/api/auth/me", response_model=UserOut, tags=["Cuentas"])
    def me(user=Depends(current_user)):
        """Consultar la cuenta autenticada sin divulgar credenciales."""
        return user

    @app.post("/api/auth/logout", status_code=204, tags=["Cuentas"])
    def logout(user=Depends(current_user), credentials=Depends(bearer)):
        """Revocar la sesión actual, incluso si aún no venció."""
        with connect(settings.database, write=True) as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (digest(credentials.credentials),))
        return Response(status_code=204)

    @app.get("/api/pets", response_model=list[PetOut], tags=["Mascotas"])
    def pets(user=Depends(current_user)):
        """Listar solamente las mascotas de la cuenta autenticada."""
        with connect(settings.database) as db:
            return [services.private_data(row) for row in db.execute(services.PET_QUERY + "WHERE p.owner_id=? ORDER BY p.rowid", (user.id,))]

    @app.post("/api/pets", status_code=201, response_model=PetOut, tags=["Mascotas"])
    def create_pet(body: PetCreate, user=Depends(current_user)):
        """Crear una mascota con consentimiento explícito sobre sus datos públicos."""
        return services.create_pet(settings.database, user.id, body)

    @app.get("/api/pets/{pet_id}", response_model=PetOut, tags=["Mascotas"])
    def pet(pet_id: UUID4, user=Depends(current_user)):
        """Consultar una mascota propia; una ajena también devuelve 404."""
        with connect(settings.database) as db:
            return services.owned_pet(db, user.id, pet_id)

    @app.patch("/api/pets/{pet_id}", response_model=PetOut, tags=["Mascotas"])
    def update_pet(pet_id: UUID4, body: PetChanges, user=Depends(current_user)):
        """Actualizar los campos enviados, sin cambiar id ni dueño."""
        return services.update_pet(settings.database, user.id, pet_id, body)

    @app.delete("/api/pets/{pet_id}", status_code=204, tags=["Mascotas"])
    def delete_pet(pet_id: UUID4, user=Depends(current_user)):
        """Borrar y revocar su chapita sin habilitar una nueva apropiación."""
        services.delete_pet(settings.database, user.id, pet_id)
        return Response(status_code=204)

    @app.post("/api/tags/{public_id}/activate", response_model=PetOut, tags=["Chapitas"])
    def activate(public_id: UUID4, body: Activation, request: Request, user=Depends(current_user)):
        """Consumir un código privado y vincular la chapita en una transacción."""
        limit(settings.database, "activate-ip", ip(request), clock(), maximum=20, window=300)
        limit(settings.database, "activate-user", str(user.id), clock(), maximum=5, window=300)
        return services.activate_tag(settings.database, user.id, public_id, body)

    @app.get("/api/public/tags/{public_id}", response_model=PublicProfile, tags=["Perfil público"])
    def public(public_id: UUID4):
        """Datos de rescate sin email de acceso, id de dueño ni secretos."""
        return services.public_profile(settings.database, public_id)

    @app.get("/p/{public_id}", response_class=HTMLResponse, include_in_schema=False)
    def public_page(public_id: UUID4, request: Request):
        profile = services.public_profile(settings.database, public_id)
        return templates.TemplateResponse(request=request, name="profile.html", context={"profile": profile, "public_id": str(public_id)})

    @app.get("/api/pets/{pet_id}/report.pdf", tags=["Reportes"],
             responses={200: {"content": {"application/pdf": {}}, "description": "Ficha PDF"}}, response_class=Response)
    def report(pet_id: UUID4, user=Depends(current_user)):
        """Generar una ficha privada descargable con la información actual."""
        with connect(settings.database) as db:
            own = services.owned_pet(db, user.id, pet_id)
        return Response(build_report(own), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="docat-{pet_id}.pdf"'})

    return app


app = create_app()
