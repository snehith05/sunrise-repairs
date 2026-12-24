"""Shared by all tests: the real API, running on a real port."""

import threading
import time

import httpx
import pytest
import uvicorn

from app.main import create_app


@pytest.fixture
def api():
    """A running copy of the API, and a client that sends it real HTTP requests."""
    server = uvicorn.Server(uvicorn.Config(create_app(), port=0, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        assert thread.is_alive(), "the API did not start"
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]  # port=0 means "any free port"

    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=60, trust_env=False) as client:
        yield client

    server.should_exit = True
    thread.join()
