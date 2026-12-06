import asyncio
import os
import uuid

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.seed import seed_demo


@pytest.fixture(autouse=True)
def isolated_navigation_cache():
    from app.scrapers import robots_cache, discovery_cache
    robots_cache.clear()
    discovery_cache.clear()
    yield
    robots_cache.clear()
    discovery_cache.clear()


@pytest.fixture
def db():
    # SQLite is an explicitly isolated test double, never an application fallback.
    test_url = os.environ.get("TEST_DATABASE_URL")
    admin_engine = None
    schema = None
    if test_url:
        url = make_url(test_url)
        if url.get_backend_name() != "postgresql" or not (url.database or "").endswith(
            "_test"
        ):
            raise ValueError(
                "TEST_DATABASE_URL must point to a dedicated PostgreSQL database ending in _test"
            )
        admin_engine = create_engine(test_url)
        schema = "test_" + uuid.uuid4().hex
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_engine(
            test_url, connect_args={"options": f"-csearch_path={schema}"}
        )
    else:
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    Base.metadata.create_all(engine)
    try:
        with Session(engine, expire_on_commit=False) as session:
            seed_demo(session)
            yield session
    finally:
        engine.dispose()
        if admin_engine:
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            admin_engine.dispose()


@pytest.fixture
def client(db, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings(), "data_mode", "demo")
    app.dependency_overrides[get_db] = lambda: db
    # Run real ASGI requests without binding a listening socket. A periodic timer
    # also lets thread completions progress in sandboxes that deny socketpair.send.
    loop = asyncio.new_event_loop()

    def tick():
        loop.call_later(0.01, tick)

    tick()
    transport = httpx.ASGITransport(app=app)
    transport_client = httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    )

    class Client:
        def request(self, method, url, **kwargs):
            return loop.run_until_complete(
                transport_client.request(method, url, **kwargs)
            )

        def get(self, url, **kwargs):
            return self.request("GET", url, **kwargs)

        def post(self, url, **kwargs):
            return self.request("POST", url, **kwargs)

    try:
        yield Client()
    finally:
        loop.run_until_complete(transport_client.aclose())
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.run_until_complete(loop.shutdown_default_executor())
        loop.close()
        app.dependency_overrides.clear()
