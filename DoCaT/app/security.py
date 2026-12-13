"""Contraseñas Argon2id; tokens opacos y códigos guardados únicamente como hashes."""
import hashlib
import math
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException

from .database import connect

passwords = PasswordHasher()
# Verificar también cuando el email no existe evita omitir el trabajo de Argon2.
DUMMY_HASH = passwords.hash(secrets.token_urlsafe(32))


def digest(value: str):
    return hashlib.sha256(value.encode()).hexdigest()


def password_matches(stored: str, supplied: str):
    try:
        return passwords.verify(stored, supplied)
    except (VerificationError, InvalidHashError):
        return False


def limit(database, scope, key, now, *, maximum, window):
    """Ventana fija persistente: un reinicio del servidor no reinicia el límite."""
    hashed = digest(key)
    with connect(database, write=True) as db:
        db.execute("DELETE FROM rate_limits WHERE window_start < ?", (now - 86400,))
        row = db.execute("SELECT * FROM rate_limits WHERE scope=? AND key_hash=?",
                         (scope, hashed)).fetchone()
        if row and now < row["window_start"] + window:
            if row["attempts"] >= maximum:
                seconds = max(1, math.ceil(row["window_start"] + window - now))
                raise HTTPException(429, "Demasiados intentos. Intentá más tarde.",
                                    headers={"Retry-After": str(seconds)})
            db.execute("UPDATE rate_limits SET attempts=attempts+1 WHERE scope=? AND key_hash=?",
                       (scope, hashed))
        else:
            db.execute("INSERT OR REPLACE INTO rate_limits VALUES (?, ?, ?, 1)",
                       (scope, hashed, now))
