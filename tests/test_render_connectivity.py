import socket
import threading
import time
from unittest.mock import Mock

import psycopg
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from backend import db, main


def test_render_resolves_fresh_ipv4_addresses_for_each_connection(monkeypatch):
    host = "ep-test-pooler.example.neon.tech"
    url = make_url(f"postgresql+psycopg://app@{host}/db?sslmode=verify-full&channel_binding=require")
    monkeypatch.setenv("RENDER", "true")
    bind = db._runtime_engine(url)
    batches = iter([["192.0.2.1", "192.0.2.1", "192.0.2.2"], ["192.0.2.3"]])

    def resolve(name, port, family, kind):
        assert (name, port, family, kind) == (host, 5432, socket.AF_INET, socket.SOCK_STREAM)
        return [(family, kind, 6, "", (addr, port)) for addr in next(batches)]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    connect = Mock(side_effect=psycopg.OperationalError("Fallo simulado"))
    monkeypatch.setattr(bind.dialect, "connect", connect)
    for expected in (["192.0.2.1", "192.0.2.2"], ["192.0.2.3"]):
        with pytest.raises(OperationalError):
            bind.connect()
        params = connect.call_args.kwargs
        assert params["hostaddr"].split(",") == expected
        assert params["host"].split(",") == [host] * len(expected)
        assert (params["sslmode"], params["channel_binding"], params["connect_timeout"]) == ("verify-full", "require", 3)


def test_health_returns_503_on_dns_failure_without_exposing_credentials(client, monkeypatch, caplog):
    monkeypatch.setenv("RENDER", "true")
    bind = db._runtime_engine(make_url("postgresql+psycopg://user:private@ep-test-pooler.example.neon.tech/db"))
    monkeypatch.setattr(main, "request_engine", lambda: bind)
    monkeypatch.setattr(socket, "getaddrinfo", Mock(side_effect=socket.gaierror("DNS unavailable")))
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"detail": "PostgreSQL no disponible"}
    assert "dns" in caplog.text and "user:private" not in caplog.text


def test_health_deadline_and_recovery(client, monkeypatch):
    release = threading.Event()
    with monkeypatch.context() as patch:
        patch.setattr(main, "database_ready", lambda: release.wait(15))
        try:
            start = time.monotonic()
            assert client.get("/health").status_code == 503
            assert time.monotonic() - start < 5
        finally:
            release.set()
    assert client.get("/health").json() == {"status": "ok"}
