"""Tests for the admin service endpoints, with the DB mocked:

POST  /agent-admin/v1/admin-services/register
PATCH /agent-admin/v1/admin-services/{did}/status
GET   /agent-admin/v1/admin-services/{did}/status
"""

from unittest.mock import MagicMock

import pytest

import services

DID = "bafybeihkoviema7g3gxyt6la7vd5ho32ictqbilu3wnlo3rs7ewhnp7lly"
NAME = "adna-gateway"
TYPE = "admin:gateway"
REGISTER = {"did": DID, "name": NAME, "type": TYPE}


def test_register_admin_service_stores_it(client, monkeypatch):
    add_admin_service = MagicMock()
    monkeypatch.setattr(services, "add_admin_service", add_admin_service)

    body = client.post("/agent-admin/v1/admin-services/register", json=REGISTER).json()

    assert body == {"status": True, "message": f"admin service '{NAME}' registered successfully", "data": None}
    add_admin_service.assert_called_once_with(DID, NAME, TYPE)


@pytest.mark.parametrize("field", ["did", "name", "type"])
def test_register_admin_service_rejects_empty_or_missing_field(client, field):
    response = client.post("/agent-admin/v1/admin-services/register", json={**REGISTER, field: ""})
    missing = client.post(
        "/agent-admin/v1/admin-services/register", json={k: v for k, v in REGISTER.items() if k != field}
    )

    assert (response.status_code, missing.status_code) == (422, 422)


@pytest.mark.parametrize("is_active, word", [(True, "safelisted"), (False, "denylisted")])
def test_update_admin_service_status(client, monkeypatch, is_active, word):
    set_status = MagicMock(return_value=True)
    monkeypatch.setattr(services, "set_admin_service_active_status", set_status)

    body = client.patch(f"/agent-admin/v1/admin-services/{DID}/status", json={"is_active": is_active}).json()

    assert body == {"status": True, "message": f"admin service is {word} successfully", "data": None}
    set_status.assert_called_once_with(DID, is_active)


def test_update_admin_service_status_unknown_admin_service(client, monkeypatch):
    monkeypatch.setattr(services, "set_admin_service_active_status", MagicMock(return_value=False))

    body = client.patch(f"/agent-admin/v1/admin-services/{DID}/status", json={"is_active": False}).json()

    assert body["status"] is False
    assert "no admin service found" in body["message"]


def test_get_admin_service_status(client, monkeypatch):
    lookup = MagicMock(return_value=True)
    monkeypatch.setattr(services, "is_admin_service_safelisted", lookup)

    body = client.get(f"/agent-admin/v1/admin-services/{DID}/status").json()

    assert body == {"status": True, "message": "admin service status fetched successfully", "data": True}
    lookup.assert_called_once_with(DID)


@pytest.mark.parametrize(
    "method, url, payload, db_function",
    [
        pytest.param("POST", "/agent-admin/v1/admin-services/register", REGISTER, "add_admin_service", id="register-admin-service"),
        pytest.param("PATCH", f"/agent-admin/v1/admin-services/{DID}/status", {"is_active": True}, "set_admin_service_active_status", id="update-status"),
        pytest.param("GET", f"/agent-admin/v1/admin-services/{DID}/status", None, "is_admin_service_safelisted", id="get-status"),
    ],
)
def test_db_error_returns_failed_status(client, monkeypatch, method, url, payload, db_function):
    monkeypatch.setattr(services, db_function, MagicMock(side_effect=RuntimeError("db down")))

    assert client.request(method, url, json=payload).json()["status"] is False
