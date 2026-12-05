"""Regression tests for #94 — error messages belong on stderr.

`Error: ...` text is a diagnostic. A script that captures stdout
(`ID=$(wpa post list --ids)`) must not receive it, and `2>/dev/null` must
be what silences it. Exit codes are unchanged; only the stream moves.
"""

import ast
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from wpa.cli import main
from wpa.config import _load_env, create_site_config
from wpa.exceptions import WPApiError, WPConnectionError
from wpa.publish import parse_markdown, publish_page


def _write_site(config_home, name, url, user="testuser", password="testpass"):
    site_dir = config_home / "wpa" / name
    site_dir.mkdir(parents=True)
    env = site_dir / ".env"
    env.write_text(f"WP_SITE_URL={url}\nWP_USER={user}\nWP_APP_PASSWORD={password}\n")
    return env


@pytest.fixture()
def config_home(tmp_path, monkeypatch):
    home = tmp_path / "config"
    home.mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    for var in ("WP_SITE_URL", "WP_USER", "WP_APP_PASSWORD", "WP_ADMIN_PATH"):
        monkeypatch.delenv(var, raising=False)
    return home


@pytest.fixture()
def site(config_home):
    _write_site(config_home, "mysite", "https://example.com")
    return config_home


def _error_response(status=404, code="rest_no_route", message="No route"):
    payload = {"code": code, "message": message}
    response = MagicMock()
    response.ok = False
    response.status_code = status
    response.content = json.dumps(payload).encode()
    response.text = json.dumps(payload)
    response.url = "https://example.com/wp-json/wp/v2/themes"
    response.headers = {"Content-Type": "application/json"}
    response.json.return_value = payload
    return response


class TestCliErrorsGoToStderr:
    """End to end through main(): stdout stays empty when a command fails."""

    def test_api_error(self, site, capsys):
        with patch("wpa.api.requests.request", return_value=_error_response()):
            code = main(["theme", "list", "--site", "mysite", "--ids"])
        captured = capsys.readouterr()
        assert code == 1
        assert captured.out == ""
        assert "Error: WordPress API returned 404" in captured.err
        assert "Message: No route" in captured.err

    def test_value_error(self, site, capsys):
        code = main(["theme", "list", "--site", "mysite", "--fields", "bogus"])
        captured = capsys.readouterr()
        assert code == 1
        assert captured.out == ""
        assert captured.err.startswith("Error: ")

    def test_usage_error_in_handler(self, site, capsys):
        code = main(
            [
                "post",
                "create",
                "--site",
                "mysite",
                "--title",
                "T",
                "--content",
                "x",
                "--stdin",
            ]
        )
        captured = capsys.readouterr()
        assert code == 1
        assert captured.out == ""
        assert "mutually exclusive" in captured.err

    def test_page_create_usage_error(self, site, tmp_path, capsys):
        md = tmp_path / "p.md"
        md.write_text("---\ntitle: T\n---\nbody\n")
        code = main(["page", "create", str(md), "--file", str(md)])
        captured = capsys.readouterr()
        assert code == 1
        assert captured.out == ""
        assert "Error: pass the markdown file once" in captured.err

    def test_user_delete_warning(self, site, capsys):
        ok = MagicMock()
        ok.ok = True
        ok.status_code = 200
        body = {"deleted": True, "previous": {"id": 7}}
        ok.content = json.dumps(body).encode()
        ok.url = "https://example.com/wp-json/wp/v2/users/7"
        ok.headers = {}
        ok.json.return_value = body
        with patch("wpa.api.requests.request", return_value=ok):
            code = main(["user", "delete", "7", "--site", "mysite"])
        captured = capsys.readouterr()
        assert code == 0
        assert "Warning: No --reassign specified." in captured.err
        assert "Warning" not in captured.out

    def test_missing_site(self, site, capsys):
        with pytest.raises(SystemExit) as exc:
            main(["theme", "list", "--site", "nope"])
        captured = capsys.readouterr()
        assert exc.value.code == 1
        assert captured.out == ""
        assert "Error: No config found for site 'nope'." in captured.err
        assert "Available sites: mysite" in captured.err


class TestConfigErrorsGoToStderr:
    def test_non_https_public_url(self, config_home, capsys):
        env = _write_site(config_home, "pub", "http://example.com")
        with pytest.raises(SystemExit):
            _load_env(env)
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Error: WP_SITE_URL must use HTTPS" in captured.err

    def test_missing_credentials(self, config_home, capsys):
        env = _write_site(config_home, "empty", "https://example.com", password="")
        with pytest.raises(SystemExit):
            _load_env(env)
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "must all be set" in captured.err

    def test_site_add_rejects_public_http(self, config_home, monkeypatch, capsys):
        inputs = iter(["http://example.com", "https://example.com", ""])
        monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))
        with pytest.raises(SystemExit):
            create_site_config(site_name="s")
        captured = capsys.readouterr()
        assert "Error: URL must start with https://" in captured.err
        assert "Error:" not in captured.out

    def test_site_add_empty_user(self, config_home, monkeypatch, capsys):
        inputs = iter(["https://example.com", ""])
        monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))
        with pytest.raises(SystemExit):
            create_site_config(site_name="s")
        captured = capsys.readouterr()
        assert "Error: WP_USER cannot be empty." in captured.err
        assert "Error:" not in captured.out

    def test_site_add_empty_password(self, config_home, monkeypatch, capsys):
        inputs = iter(["https://example.com", "user"])
        monkeypatch.setattr("builtins.input", lambda prompt: next(inputs))
        monkeypatch.setattr("getpass.getpass", lambda prompt: "")
        with pytest.raises(SystemExit):
            create_site_config(site_name="s")
        captured = capsys.readouterr()
        assert "Error: WP_APP_PASSWORD cannot be empty." in captured.err
        assert "Error:" not in captured.out


class TestPublishErrorsGoToStderr:
    def test_file_not_found(self, tmp_path, capsys):
        with pytest.raises(SystemExit):
            parse_markdown(str(tmp_path / "missing.md"))
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Error: File not found" in captured.err

    def test_missing_title(self, tmp_path, capsys):
        md = tmp_path / "p.md"
        md.write_text("---\nslug: x\n---\nbody\n")
        with pytest.raises(SystemExit):
            parse_markdown(str(md))
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "must include 'title'" in captured.err

    def test_invalid_status(self, tmp_path, capsys):
        md = tmp_path / "p.md"
        md.write_text("---\ntitle: T\nstatus: bogus\n---\nbody\n")
        with pytest.raises(SystemExit):
            parse_markdown(str(md))
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Error: Invalid status 'bogus'" in captured.err

    def test_api_error(self, capsys):
        client = MagicMock()
        client.post.side_effect = WPApiError(500, "boom", "Server broke")
        assert publish_page(client, "T", "", "draft", "<p>x</p>") == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Error: WordPress API returned 500" in captured.err
        assert "Message: Server broke" in captured.err

    def test_connection_error(self, capsys):
        client = MagicMock()
        client.post.side_effect = WPConnectionError("no route to host")
        assert publish_page(client, "T", "", "draft", "<p>x</p>") == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Error: no route to host" in captured.err


def _diagnostic_prints_on_stdout(path):
    """Yield line numbers of print() calls whose text starts with Error/Warning
    but which do not pass file=..."""
    tree = ast.parse(path.read_text(), filename=str(path))
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "print"
            and node.args
        ):
            continue
        first = node.args[0]
        if isinstance(first, ast.JoinedStr) and first.values:
            first = first.values[0]
        if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
            continue
        if not first.value.startswith(("Error", "Warning")):
            continue
        if not any(kw.arg == "file" for kw in node.keywords):
            yield node.lineno


@pytest.mark.parametrize(
    "path",
    sorted(Path(__file__).parent.parent.joinpath("wpa").glob("*.py")),
    ids=lambda p: p.name,
)
def test_no_module_prints_errors_to_stdout(path):
    """Guard: a new `print("Error: ...")` without file=sys.stderr fails here."""
    assert list(_diagnostic_prints_on_stdout(path)) == []
