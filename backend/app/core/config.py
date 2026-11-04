import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_url: str
    frontend_origins: tuple[str, ...]

    @classmethod
    def from_env(cls):
        default_path = Path(__file__).resolve().parents[2] / "data" / "appmonitor.db"
        return cls(
            database_url=os.getenv("DATABASE_URL", f"sqlite:///{default_path.as_posix()}"),
            frontend_origins=tuple(
                origin.strip()
                for origin in os.getenv(
                    "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
                ).split(",")
                if origin.strip()
            ),
        )
