from backend.db import database_url


def test_neon_urls_respect_the_active_database(monkeypatch):
    pooled = "postgresql://owner@ep-example-pooler.example/db?sslmode=require"
    direct = "postgresql://owner@ep-example.example/db?sslmode=require"
    monkeypatch.setenv("DATABASE_URL", pooled)
    monkeypatch.setenv("DATABASE_URL_UNPOOLED", direct)
    url = database_url()
    assert (url.drivername, url.host, url.query["sslmode"]) == (
        "postgresql+psycopg", "ep-example-pooler.example", "require"
    )
    assert database_url(direct=True).host == "ep-example.example"
    monkeypatch.setenv("DATABASE_URL", pooled.replace("/db?", "/another_test?"))
    assert database_url(direct=True).database == "another_test"
