"""Tests for POST /agent-admin/v1/safelist/check, with the DB call mocked."""

from unittest.mock import patch

URL = "/agent-admin/v1/safelist/check"


ID_A = "bafybeie5nqv6kd3qnfjupgvz34woh3oksc3iau6abmyajn7qvtf6d2ho34"
ID_B = "bafybeicg2rebjoofv4kbyovkw7af3rpiitvnl6i7ckcywaq6xjcxnc2mby"
ID_C = "bafybeiasb5vpmaounyilfuxbd3lryvosl4yefqrfahsb2esg46q6tu6y5q"
ID_UNKNOWN = "bafybeiemxf5abjwjbikoz4mc3a3dla6ual3jsgpdr4cjr3oz3evfyavhwq"


def test_splits_dids_into_safelist_and_denylist(client):
    # Duplicates are dropped and unknown DIDs are denylisted. Order isn't guaranteed, so lists are sorted.
    with patch("services.get_safelisted_actors", return_value={ID_A, ID_C}) as mock:
        resp = client.post(URL, json={"dids": [ID_C, ID_B, ID_A, ID_C, ID_UNKNOWN]})

    mock.assert_called_once()
    assert sorted(mock.call_args.args[0]) == sorted([ID_A, ID_B, ID_C, ID_UNKNOWN])
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] is True
    assert {key: sorted(dids) for key, dids in body["data"].items()} == {
        "safelist": sorted([ID_A, ID_C]),
        "denylist": sorted([ID_B, ID_UNKNOWN]),
    }


def test_db_error_returns_failed_status(client):
    with patch("services.get_safelisted_actors", side_effect=RuntimeError("db down")):
        resp = client.post(URL, json={"dids": [ID_A]})

    body = resp.json()
    assert body["status"] is False
    assert body["data"] == {"safelist": [], "denylist": []}


def test_rejects_empty_did_list(client):
    assert client.post(URL, json={"dids": []}).status_code == 422
