"""Tests for the admin service queries in db.py."""

import pytest

import db

NEW_DID = "bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi"


def _rows(pool):
    with pool.connection() as conn:
        return conn.execute("SELECT did, name, type, is_active FROM admin_services ORDER BY did").fetchall()


def test_add_admin_service_stores_active_admin_service(test_pool):
    db.add_admin_service(NEW_DID, "new-gateway", "admin:gateway")

    assert _rows(test_pool) == [(NEW_DID, "new-gateway", "admin:gateway", True)]


def test_add_admin_service_again_updates_only_name_and_type(seed, test_pool):
    # The denylisted one stays denylisted: registering again must not undo a revocation.
    db.add_admin_service(seed.inactive_admin_service, "renamed-gateway", "admin:other")

    assert sorted(_rows(test_pool)) == sorted([
        (seed.active_admin_service, seed.active_admin_service_name, "admin:gateway", True),
        (seed.inactive_admin_service, "renamed-gateway", "admin:other", False),
    ])


@pytest.mark.parametrize(
    "did_field, expected",
    [("active_admin_service", True), ("inactive_admin_service", False), ("unknown", False)],
)
def test_is_admin_service_safelisted(seed, did_field, expected):
    assert db.is_admin_service_safelisted(getattr(seed, did_field)) is expected


def test_set_admin_service_active_status(seed):
    assert db.set_admin_service_active_status(seed.active_admin_service, False) is True
    assert db.is_admin_service_safelisted(seed.active_admin_service) is False

    assert db.set_admin_service_active_status(seed.unknown, False) is False
