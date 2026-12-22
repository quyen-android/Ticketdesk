from unittest.mock import MagicMock, patch

import pytest
from django.db import OperationalError

from config.settings.base import _build_database_config


@pytest.mark.django_db
def test_healthz_returns_ok_without_auth(client):
    res = client.get("/healthz/")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_healthz_returns_503_when_db_unavailable(client):
    broken_cursor = MagicMock()
    broken_cursor.__enter__.side_effect = OperationalError("db down")
    with patch("config.views.connection.cursor", return_value=broken_cursor):
        res = client.get("/healthz/")
    assert res.status_code == 503
    assert res.json() == {"status": "error", "database": "unavailable"}


def test_build_database_config_parses_database_url():
    cfg = _build_database_config(
        "postgresql://ticket_user:p%40ssword@db.neon.tech:5432/ticketdesk?sslmode=require"
    )
    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["NAME"] == "ticketdesk"
    assert cfg["USER"] == "ticket_user"
    assert cfg["PASSWORD"] == "p@ssword"
    assert cfg["HOST"] == "db.neon.tech"
    assert cfg["PORT"] == "5432"
    assert cfg["OPTIONS"] == {"sslmode": "require"}
