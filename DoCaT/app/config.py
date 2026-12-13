import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    database: Path
    session_seconds: int = 3600

    def __post_init__(self):
        if not 300 <= self.session_seconds <= 86400:
            raise ValueError("La sesión debe durar entre 300 y 86400 segundos")

    @classmethod
    def from_env(cls):
        path = Path(os.getenv("DOCAT_DB_PATH", "data/docat.db"))
        if not path.is_absolute():
            path = ROOT / path
        return cls(path, int(os.getenv("DOCAT_SESSION_SECONDS", "3600")))
