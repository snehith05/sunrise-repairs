"""Shared by all tests: the real API, running on a real port, with an empty database."""

import threading
import time
from datetime import datetime

import httpx
import pytest
import uvicorn

from app import slots
from app.main import create_app


@pytest.fixture(autouse=True)
def set_time(monkeypatch):
    """Tests run at a fixed time, so they pass on any day. A test can move the clock."""

    def set_to(moment):
        monkeypatch.setattr(slots, "now", lambda: datetime.fromisoformat(moment).replace(tzinfo=slots.PUNE))

    set_to("2027-02-12T09:00")  # a Friday morning
    return set_to


@pytest.fixture
def app(tmp_path):
    app = create_app(tmp_path / "test.db")
    yield app
    app.state.engine.dispose()


@pytest.fixture
def engine(app):
    """The API's own database connections, for looking behind the scenes."""
    return app.state.engine


@pytest.fixture
def api(app):
    """A client that sends real HTTP requests to a running copy of the API."""
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        assert thread.is_alive(), "the API did not start"
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]  # port=0 means "any free port"

    # verify=False only skips loading certificates (0.8 seconds per test). This is plain http.
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=60, trust_env=False, verify=False) as client:
        yield client

    server.should_exit = True
    thread.join()
