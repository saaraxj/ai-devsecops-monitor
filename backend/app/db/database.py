from pathlib import Path

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.db.models import Base


class Database:
    def __init__(self, url: str):
        parsed = make_url(url)
        if parsed.get_backend_name() != "sqlite":
            raise ValueError("This milestone supports SQLite only")
        if parsed.database and parsed.database != ":memory:":
            Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def configure_sqlite(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA busy_timeout=5000")
            connection.execute("PRAGMA journal_mode=WAL")

        self.session = sessionmaker(self.engine, expire_on_commit=False)

    def initialize(self):
        # M2 is an additive migration: create the two system tables and indexes.
        # create_all never rewrites existing M1 process tables or historical rows.
        Base.metadata.create_all(self.engine)
        # M3: optional process I/O is unknown for legacy rows, never backfilled.
        with self.engine.begin() as connection:
            columns = {
                column["name"] for column in inspect(connection).get_columns("metric_samples")
            }
            for name in ("io_read_bytes", "io_write_bytes", "io_read_count", "io_write_count"):
                if name not in columns:
                    connection.exec_driver_sql(
                        f"ALTER TABLE metric_samples ADD COLUMN {name} INTEGER"
                    )
