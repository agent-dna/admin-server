"""Tests for the service key required on every endpoint."""

import pytest
from fastapi.routing import APIRoute

from main import app
from security import SERVICE_KEY_HEADER, check_service_key_config, settings

ENDPOINTS = [
    (method, route.path)
    for route in app.routes
    if isinstance(route, APIRoute)
    for method in sorted(route.methods)
]


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_endpoint_rejects_missing_key(anonymous_client, method, path):
    assert anonymous_client.request(method, path).status_code == 401


def test_rejects_wrong_key(anonymous_client):
    response = anonymous_client.get(
        "/agent-admin/v1/users", headers={SERVICE_KEY_HEADER: "wrong-key"}
    )

    assert response.status_code == 401


@pytest.mark.parametrize("key", ["", "x" * 63], ids=["missing", "too-short"])
def test_startup_check_rejects_weak_key(monkeypatch, key):
    monkeypatch.setattr(settings, "service_api_key", key)

    with pytest.raises(RuntimeError):
        check_service_key_config()
