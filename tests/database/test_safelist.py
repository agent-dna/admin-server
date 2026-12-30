"""Tests for the safelist queries in db.py."""

import pytest

import db


@pytest.mark.parametrize(
    "did_field, expected",
    [("active_agent", True), ("inactive_agent", False), ("unknown", False)],
)
def test_is_agent_safelisted(seed, did_field, expected):
    assert db.is_agent_safelisted(getattr(seed, did_field)) is expected


def test_get_safelisted_actors_checks_agents_users_and_admin_services(seed):
    result = db.get_safelisted_actors(
        [
            seed.active_agent,
            seed.inactive_agent,
            seed.active_user,
            seed.inactive_user,
            seed.active_admin_service,
            seed.inactive_admin_service,
            seed.unknown,
        ]
    )

    assert result == {seed.active_agent, seed.active_user, seed.active_admin_service}
