"""Una conexión por operación; SQLite impone las relaciones y la unicidad."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pets (
    id TEXT PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    photo TEXT NOT NULL CHECK(photo IN ('dog', 'cat')),
    status TEXT NOT NULL CHECK(status IN ('normal', 'perdido')),
    medical_notes TEXT NOT NULL,
    behavior_notes TEXT NOT NULL,
    area TEXT NOT NULL,
    contact_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    alternate_name TEXT,
    alternate_phone TEXT
);
CREATE INDEX IF NOT EXISTS pets_owner ON pets(owner_id);
CREATE TABLE IF NOT EXISTS tags (
    public_id TEXT PRIMARY KEY,
    activation_hash TEXT,
    pet_id TEXT UNIQUE REFERENCES pets(id) ON DELETE SET NULL,
    claimed_by INTEGER REFERENCES users(id),
    state TEXT NOT NULL CHECK(state IN ('new','active','revoked')),
    CHECK (
        (state = 'new' AND activation_hash IS NOT NULL AND pet_id IS NULL AND claimed_by IS NULL)
        OR (state = 'active' AND activation_hash IS NULL AND pet_id IS NOT NULL AND claimed_by IS NOT NULL)
        OR (state = 'revoked' AND activation_hash IS NULL AND pet_id IS NULL)
    )
);
CREATE TABLE IF NOT EXISTS rate_limits (
    scope TEXT NOT NULL,
    key_hash TEXT NOT NULL,
    window_start REAL NOT NULL,
    attempts INTEGER NOT NULL,
    PRIMARY KEY(scope, key_hash)
);
"""


@contextmanager
def connect(path: Path, *, write=False):
    connection = sqlite3.connect(str(path), timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        if write:
            # Serializa comprobación + escritura para evitar activaciones dobles.
            connection.execute("BEGIN IMMEDIATE")
        yield connection
        if write:
            connection.commit()
    except BaseException:
        if connection.in_transaction:
            connection.rollback()
        raise
    finally:
        connection.close()


def initialize(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)
