import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from loguru import logger
from rich.pretty import pprint

from libgoogle import connect, set_debug

logger.remove()
logger.add(sys.stderr, level="TRACE")


def test_gcal() -> None:
    print()
    gcal = connect("calendar.readonly", "v3")
    calendars = gcal.calendarList().list().execute()
    for item in calendars["items"]:
        pprint(item)
        break


def test_scope_prefix_stripping() -> None:
    """Test that full URL scope is normalized to short form."""
    print()
    gcal = connect("https://www.googleapis.com/auth/calendar.readonly", "v3")
    calendars = gcal.calendarList().list().execute()
    assert "items" in calendars


def test_gdrive() -> None:
    print()
    gdrive = connect("drive", "v3")
    about = gdrive.about().get(fields="user").execute()
    pprint(about)


def test_gmail() -> None:
    print()
    gmail = connect("gmail.readonly", "v1")
    labels = gmail.users().labels().list(userId="me").execute()
    for item in labels["labels"]:
        pprint(item)
        break


def test_debug() -> None:
    print()
    set_debug(True)

    gcal = connect("calendar.readonly", "v3")
    calendars = gcal.calendarList().list().execute()
    for item in calendars["items"]:
        pprint(item)
        break

    gdrive = connect("drive", "v3")
    about = gdrive.about().get(fields="user").execute()
    pprint(about)

    gmail = connect("gmail.readonly", "v1")
    labels = gmail.users().labels().list(userId="me").execute()
    for item in labels["labels"]:
        pprint(item)
        break

    set_debug(False)


def test_stale_refresh_token_signs_in_again(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Test that a revoked refresh token falls back to signing in again."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    (tmp_path / "config" / "libgoogle").mkdir(parents=True)
    (tmp_path / "config" / "libgoogle" / "credentials.json").write_text("{}")
    token_file = tmp_path / "cache" / "libgoogle" / "calendar.readonly-token.json"
    token_file.parent.mkdir(parents=True)
    token_file.write_text(
        json.dumps(
            {
                "token": "stale",
                "refresh_token": "revoked",
                "client_id": "id",
                "client_secret": "secret",
                "expiry": "2000-01-01T00:00:00Z",
            }
        )
    )

    def refresh(*_args: Any) -> None:
        raise RefreshError("invalid_grant: Bad Request")  # type: ignore[no-untyped-call]

    monkeypatch.setattr(Credentials, "refresh", refresh)
    flow = MagicMock()
    flow.run_local_server.return_value = Credentials(token="fresh")  # type: ignore[no-untyped-call]
    monkeypatch.setattr(
        "libgoogle.InstalledAppFlow.from_client_secrets_file", MagicMock(return_value=flow)
    )
    monkeypatch.setattr("libgoogle.build", MagicMock())

    connect("calendar.readonly", "v3")

    flow.run_local_server.assert_called_once()
    assert json.loads(token_file.read_text())["token"] == "fresh"
