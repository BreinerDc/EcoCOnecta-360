import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


def env_file():
    root = Path(__file__).resolve().parents[1]
    local = root / ".env.local"
    return local if local.exists() and not (root / ".env").exists() else root / ".env"


def database_url(*, direct=False):
    load_dotenv(env_file())
    if os.getenv("DATABASE_URL"):
        url = make_url(os.environ["DATABASE_URL"])
        if direct and os.getenv("DATABASE_URL_UNPOOLED"):
            candidate = make_url(os.environ["DATABASE_URL_UNPOOLED"])
            # Un cambio explícito de base (p. ej. _test) nunca debe migrar producción.
            if (url.host or "").replace("-pooler.", ".", 1) == candidate.host and (
                url.database, url.port, url.username
            ) == (candidate.database, candidate.port, candidate.username):
                url = candidate
        return url.set(drivername="postgresql+psycopg") if url.drivername == "postgresql" else url
    if not os.getenv("PGPASSWORD"):
        raise RuntimeError("Configure DATABASE_URL o las variables PG* (ver .env.example)")
    return URL.create(
        "postgresql+psycopg", username=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"], host=os.getenv("PGHOST", "db"),
        port=int(os.getenv("PGPORT", "5432")), database=os.environ["PGDATABASE"],
    )


@lru_cache
def engine():
    url = database_url()
    if os.getenv("DB_APP_PASSWORD"):
        url = url.set(username=os.getenv("DB_APP_USER") or "ecoconecta_app", password=os.environ["DB_APP_PASSWORD"])
    return create_engine(url, pool_pre_ping=True)


@lru_cache
def panel_engine():
    url = database_url()
    return create_engine(url.set(username=os.getenv("DB_PANEL_USER") or "ecoconecta_panel", password=os.environ["DB_PANEL_PASSWORD"]),
                         pool_pre_ping=True)


def get_session():
    with Session(panel_engine() if os.getenv("DB_PANEL_PASSWORD") else engine()) as session:
        # La dependencia es dueña de la transacción, incluso en errores HTTP.
        with session.begin():
            yield session
