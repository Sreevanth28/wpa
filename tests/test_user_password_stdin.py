"""Tests for #92 — `wpa user create --password-stdin` reads the password
before site selection.

    printf '%s\\n' "$PW" | wpa user create --username j --email j@x --password-stdin

With several sites configured and no --site, the interactive site prompt
would otherwise consume the piped password as its answer and crash.
"""

import io
import sys
from unittest.mock import MagicMock, patch

import pytest

from wpa.cli import main
from wpa.user import read_password_stdin

CREATE = ["user", "create", "--username", "j", "--email", "j@example.com"]


def _pipe(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


class TestReadPasswordStdin:
    def test_returns_first_line_without_newline(self):
        assert read_password_stdin(io.StringIO("hunter2\n")) == "hunter2"

    def test_reads_only_the_first_line(self):
        assert read_password_stdin(io.StringIO("one\ntwo\n")) == "one"

    def test_keeps_other_whitespace(self):
        assert read_password_stdin(io.StringIO(" pw \n")) == " pw "

    def test_no_trailing_newline(self):
        assert read_password_stdin(io.StringIO("hunter2")) == "hunter2"

    def test_empty_raises(self):
        with pytest.raises(ValueError, match="Password cannot be empty"):
            read_password_stdin(io.StringIO(""))

    def test_blank_line_raises(self):
        with pytest.raises(ValueError, match="Password cannot be empty"):
            read_password_stdin(io.StringIO("\n"))

    def test_defaults_to_sys_stdin(self, monkeypatch):
        _pipe(monkeypatch, "from-sys\n")
        assert read_password_stdin() == "from-sys"


@pytest.fixture
def two_sites(tmp_path, monkeypatch):
    config_home = tmp_path / "config"
    for name in ("alpha", "beta"):
        site_dir = config_home / "wpa" / name
        site_dir.mkdir(parents=True)
        (site_dir / ".env").write_text(
            f"WP_SITE_URL=https://{name}.example.com\nWP_USER=u\nWP_APP_PASSWORD=p\n"
        )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_home))


class TestPasswordStdinWithInteractiveSiteSelection:
    """stdin carries the password, so it cannot also answer a site prompt."""

    def test_multiple_sites_without_site_flag_is_a_clear_error(
        self, two_sites, monkeypatch, capsys
    ):
        _pipe(monkeypatch, "hunter2-secret\n")

        with patch("wpa.api.requests.request") as request:
            result = main([*CREATE, "--password-stdin"])

        assert result == 1
        captured = capsys.readouterr()
        assert "--site" in captured.err
        assert "--password-stdin" in captured.err
        request.assert_not_called()

    def test_password_never_echoed(self, two_sites, monkeypatch, capsys):
        _pipe(monkeypatch, "hunter2-secret\n")

        with patch("wpa.api.requests.request"):
            main([*CREATE, "--password-stdin"])

        captured = capsys.readouterr()
        assert "hunter2-secret" not in captured.out
        assert "hunter2-secret" not in captured.err

    def test_site_flag_still_works(self, two_sites, monkeypatch):
        _pipe(monkeypatch, "hunter2-secret\n")
        client = MagicMock()
        client.post.return_value = {"id": 7, "slug": "j", "email": "j@example.com"}

        with patch("wpa.cli.WPApiClient.from_config", return_value=client):
            result = main([*CREATE, "--site", "alpha", "--password-stdin"])

        assert result == 0
        assert client.post.call_args[1]["data"]["password"] == "hunter2-secret"


class TestPasswordReadBeforeSiteSelection:
    def test_password_is_read_before_config_is_resolved(self, monkeypatch):
        _pipe(monkeypatch, "hunter2-secret\n")
        order = []
        client = MagicMock()
        client.post.return_value = {"id": 7}

        def from_config(*args, **kwargs):
            # By the time the site is resolved, the password line is gone.
            order.append(("config", sys.stdin.read()))
            return client

        with patch("wpa.cli.WPApiClient.from_config", side_effect=from_config):
            result = main([*CREATE, "--password-stdin"])

        assert result == 0
        assert order == [("config", "")]

    def test_empty_password_creates_nothing_and_resolves_no_site(
        self, monkeypatch, capsys
    ):
        _pipe(monkeypatch, "\n")

        with patch("wpa.cli.WPApiClient.from_config") as from_config:
            result = main([*CREATE, "--password-stdin"])

        assert result == 1
        assert "Password cannot be empty" in capsys.readouterr().err
        from_config.assert_not_called()

    def test_without_flag_stdin_is_untouched(self, monkeypatch):
        class _ExplodingStdin:
            def read(self, *args):  # pragma: no cover - only runs on regression
                raise AssertionError("stdin was read without --password-stdin")

            readline = read

        monkeypatch.setattr("sys.stdin", _ExplodingStdin())
        client = MagicMock()
        client.post.return_value = {"id": 7}

        with patch("wpa.cli.WPApiClient.from_config", return_value=client):
            result = main([*CREATE, "--site", "alpha"])

        assert result == 0
