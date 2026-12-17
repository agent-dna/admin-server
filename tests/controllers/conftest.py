"""Shared fixtures for controller tests. DB calls are mocked per test."""

import pytest
from fastapi.testclient import TestClient

from main import app
from security import SERVICE_KEY_HEADER, settings

SERVICE_KEY = "test-service-key-" + "x" * 64


@pytest.fixture
def anonymous_client(monkeypatch):
    """A client that sends no service key."""
    monkeypatch.setattr(settings, "service_api_key", SERVICE_KEY)
    # Not used as a context manager, so the app's lifespan (DB init) doesn't run.
    return TestClient(app)


@pytest.fixture
def client(anonymous_client):
    anonymous_client.headers[SERVICE_KEY_HEADER] = SERVICE_KEY
    return anonymous_client
