from pathlib import Path
from sqlalchemy import create_engine
from backend.db import database_url


def main():
    with create_engine(database_url(direct=True)).begin() as conn:
        conn.exec_driver_sql(Path("database/seed_demo.sql").read_text(encoding="utf-8"))
    print("Seed DEMO aplicado. Dos solicitudes programadas; reglas sin aprobar, sin puntos.")


if __name__ == "__main__":
    main()
