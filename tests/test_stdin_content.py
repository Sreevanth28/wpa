"""Tests for #95 — stdin content input beyond `post create --stdin`.

    echo "<p>New</p>" | wpa post update 42 --stdin
    echo "<p>New</p>" | wpa page update 42 --stdin
    echo "<p>Hi</p>"  | wpa page create --title About --stdin
    generate-md       | wpa post create --file -
    generate-md       | wpa page create -
    generate-md       | wpa publish -

`--stdin` carries raw HTML, exactly as `post create --stdin` does. `-` as the
markdown file argument carries a markdown document with YAML frontmatter, the
equivalent of wp-cli's `wp post create -`. Both read stdin before the site
config is resolved, so stdin can never be consumed by the site prompt.
"""

import io
from unittest.mock import MagicMock, patch

import pytest

from wpa.cli import main
from wpa.publish import parse_markdown

MARKDOWN = "---\ntitle: From Stdin\nslug: from-stdin\n---\n# Heading\n\nBody text.\n"


class _ExplodingStdin:
    """A stdin that fails the test if anything reads it."""

    def read(self, *args):  # pragma: no cover - only runs on regression
        raise AssertionError("stdin was read without --stdin or '-'")

    readline = read


@pytest.fixture
def client():
    mock = MagicMock()
    mock.post.return_value = {"id": 101, "status": "draft"}
    mock.site_url = "https://example.com"
    mock.admin_path = "wp-admin"
    with patch("wpa.cli.WPApiClient.from_config", return_value=mock):
        yield mock


def _pipe(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))


def _payload(client):
    return client.post.call_args[1]["data"]


def _endpoint(client):
    return client.post.call_args[0][0]


@pytest.fixture
def two_sites(tmp_path, monkeypatch):
    """Two configured sites, so omitting --site would need the prompt."""
    config_home = tmp_path / "config"
    for name in ("alpha", "beta"):
        site_dir = config_home / "wpa" / name
        site_dir.mkdir(parents=True)
        (site_dir / ".env").write_text(
            f"WP_SITE_URL=https://{name}.example.com\nWP_USER=u\nWP_APP_PASSWORD=p\n"
        )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_home))
    with patch("wpa.api.requests.request") as request:
        yield request


# --- parse_markdown("-") ---


class TestParseMarkdownFromStdin:
    def test_dash_reads_the_given_stream(self):
        data = parse_markdown("-", stream=io.StringIO(MARKDOWN))
        assert data["title"] == "From Stdin"
        assert data["slug"] == "from-stdin"
        assert data["status"] == "draft"
        assert "<h1>Heading</h1>" in data["content"]

    def test_dash_defaults_to_sys_stdin(self, monkeypatch):
        _pipe(monkeypatch, MARKDOWN)
        assert parse_markdown("-")["title"] == "From Stdin"

    def test_empty_stdin_exits(self, capsys):
        with pytest.raises(SystemExit) as exc:
            parse_markdown("-", stream=io.StringIO("  \n"))
        assert exc.value.code == 1
        assert "standard input was empty" in capsys.readouterr().out

    def test_missing_title_names_standard_input(self, capsys):
        with pytest.raises(SystemExit):
            parse_markdown("-", stream=io.StringIO("---\nslug: x\n---\nBody\n"))
        assert "standard input" in capsys.readouterr().out

    def test_invalid_status_names_standard_input(self, capsys):
        text = "---\ntitle: T\nstatus: bogus\n---\nBody\n"
        with pytest.raises(SystemExit):
            parse_markdown("-", stream=io.StringIO(text))
        assert "standard input" in capsys.readouterr().out

    def test_a_file_named_by_path_does_not_read_stdin(self, monkeypatch, tmp_path):
        monkeypatch.setattr("sys.stdin", _ExplodingStdin())
        md = tmp_path / "a.md"
        md.write_text(MARKDOWN)
        assert parse_markdown(str(md))["title"] == "From Stdin"


# --- post create --file - ---


class TestPostCreateFileDash:
    def test_markdown_comes_from_stdin(self, client, monkeypatch):
        _pipe(monkeypatch, MARKDOWN)
        result = main(["post", "create", "--file", "-"])
        assert result == 0
        payload = _payload(client)
        assert payload["title"] == "From Stdin"
        assert payload["slug"] == "from-stdin"
        assert payload["status"] == "draft"
        assert "<h1>Heading</h1>" in payload["content"]

    def test_cli_flags_override_frontmatter(self, client, monkeypatch):
        _pipe(monkeypatch, MARKDOWN)
        main(["post", "create", "--file", "-", "--title", "Override"])
        assert _payload(client)["title"] == "Override"

    def test_file_dash_and_stdin_are_mutually_exclusive(
        self, client, monkeypatch, capsys
    ):
        _pipe(monkeypatch, MARKDOWN)
        result = main(["post", "create", "--file", "-", "--stdin"])
        assert result == 1
        assert "mutually exclusive" in capsys.readouterr().out
        client.post.assert_not_called()

    def test_multiple_sites_without_site_flag_is_a_clear_error(
        self, two_sites, monkeypatch, capsys
    ):
        _pipe(monkeypatch, MARKDOWN)
        result = main(["post", "create", "--file", "-"])
        assert result == 1
        assert "--site" in capsys.readouterr().out
        two_sites.assert_not_called()


# --- post update --stdin ---


class TestPostUpdateStdin:
    def test_content_comes_from_stdin(self, client, monkeypatch, capsys):
        _pipe(monkeypatch, "<p>Regenerated</p>\n")
        result = main(["post", "update", "42", "--stdin"])
        assert result == 0
        assert _endpoint(client) == "posts/42"
        assert _payload(client) == {"content": "<p>Regenerated</p>\n"}
        assert "Post 42 updated successfully!" in capsys.readouterr().out

    def test_other_flags_still_apply(self, client, monkeypatch):
        _pipe(monkeypatch, "<p>x</p>")
        main(["post", "update", "42", "--stdin", "--title", "T", "--status", "draft"])
        assert _payload(client) == {
            "content": "<p>x</p>",
            "title": "T",
            "status": "draft",
        }

    def test_stdin_and_content_are_mutually_exclusive(
        self, client, monkeypatch, capsys
    ):
        _pipe(monkeypatch, "<p>x</p>")
        result = main(["post", "update", "42", "--stdin", "--content", "<p>y</p>"])
        assert result == 1
        assert "mutually exclusive" in capsys.readouterr().out
        client.post.assert_not_called()

    def test_empty_stdin_updates_nothing(self, client, monkeypatch, capsys):
        _pipe(monkeypatch, "")
        result = main(["post", "update", "42", "--stdin"])
        assert result == 1
        assert "standard input was empty" in capsys.readouterr().out
        client.post.assert_not_called()

    def test_content_flag_does_not_read_stdin(self, client, monkeypatch):
        monkeypatch.setattr("sys.stdin", _ExplodingStdin())
        assert main(["post", "update", "42", "--content", "<p>x</p>"]) == 0

    def test_multiple_sites_without_site_flag_is_a_clear_error(
        self, two_sites, monkeypatch, capsys
    ):
        _pipe(monkeypatch, "<p>x</p>")
        result = main(["post", "update", "42", "--stdin"])
        assert result == 1
        assert "--site" in capsys.readouterr().out
        two_sites.assert_not_called()


# --- page update --stdin ---


class TestPageUpdateStdin:
    def test_content_comes_from_stdin(self, client, monkeypatch, capsys):
        _pipe(monkeypatch, "<p>Regenerated</p>")
        result = main(["page", "update", "7", "--stdin", "--parent", "3"])
        assert result == 0
        assert _endpoint(client) == "pages/7"
        assert _payload(client) == {"content": "<p>Regenerated</p>", "parent": 3}
        assert "Page 7 updated successfully!" in capsys.readouterr().out

    def test_stdin_and_content_are_mutually_exclusive(
        self, client, monkeypatch, capsys
    ):
        _pipe(monkeypatch, "<p>x</p>")
        result = main(["page", "update", "7", "--stdin", "--content", "<p>y</p>"])
        assert result == 1
        assert "mutually exclusive" in capsys.readouterr().out
        client.post.assert_not_called()

    def test_empty_stdin_updates_nothing(self, client, monkeypatch, capsys):
        _pipe(monkeypatch, "\n")
        result = main(["page", "update", "7", "--stdin"])
        assert result == 1
        assert "standard input was empty" in capsys.readouterr().out
        client.post.assert_not_called()

    def test_content_flag_does_not_read_stdin(self, client, monkeypatch):
        monkeypatch.setattr("sys.stdin", _ExplodingStdin())
        assert main(["page", "update", "7", "--content", "<p>x</p>"]) == 0

    def test_multiple_sites_without_site_flag_is_a_clear_error(
        self, two_sites, monkeypatch, capsys
    ):
        _pipe(monkeypatch, "<p>x</p>")
        result = main(["page", "update", "7", "--stdin"])
        assert result == 1
        assert "--site" in capsys.readouterr().out
        two_sites.assert_not_called()


# --- page create --stdin, page create -, page create --file - ---


class TestPageCreateStdin:
    def test_html_content_comes_from_stdin(self, client, monkeypatch, capsys):
        _pipe(monkeypatch, "<p>About us</p>")
        result = main(["page", "create", "--title", "About", "--stdin"])
        assert result == 0
        assert _endpoint(client) == "pages"
        payload = _payload(client)
        assert payload["title"] == "About"
        assert payload["content"] == "<p>About us</p>"
        assert payload["status"] == "draft"
        assert "Page created successfully!" in capsys.readouterr().out

    def test_title_is_still_required(self, client, monkeypatch, capsys):
        _pipe(monkeypatch, "<p>x</p>")
        result = main(["page", "create", "--stdin"])
        assert result == 1
        assert "--title" in capsys.readouterr().out
        client.post.assert_not_called()

    def test_empty_stdin_creates_nothing(self, client, monkeypatch, capsys):
        _pipe(monkeypatch, "")
        result = main(["page", "create", "--title", "About", "--stdin"])
        assert result == 1
        assert "standard input was empty" in capsys.readouterr().out
        client.post.assert_not_called()

    @pytest.mark.parametrize(
        "extra",
        [
            ["--content", "<p>y</p>"],
            ["-"],
            ["--file", "-"],
        ],
    )
    def test_stdin_excludes_other_content_sources(
        self, client, monkeypatch, capsys, extra
    ):
        _pipe(monkeypatch, "<p>x</p>")
        result = main(["page", "create", "--title", "About", "--stdin", *extra])
        assert result == 1
        assert "mutually exclusive" in capsys.readouterr().out
        client.post.assert_not_called()

    @pytest.mark.parametrize("file_args", [["-"], ["--file", "-"]])
    def test_markdown_comes_from_stdin(self, client, monkeypatch, file_args):
        _pipe(monkeypatch, MARKDOWN)
        result = main(["page", "create", *file_args, "--parent", "12"])
        assert result == 0
        payload = _payload(client)
        assert payload["title"] == "From Stdin"
        assert payload["slug"] == "from-stdin"
        assert payload["parent"] == 12
        assert "<h1>Heading</h1>" in payload["content"]

    def test_content_flag_does_not_read_stdin(self, client, monkeypatch):
        monkeypatch.setattr("sys.stdin", _ExplodingStdin())
        result = main(["page", "create", "--title", "T", "--content", "<p>x</p>"])
        assert result == 0

    @pytest.mark.parametrize(
        "args",
        [
            ["page", "create", "--title", "About", "--stdin"],
            ["page", "create", "-"],
        ],
    )
    def test_multiple_sites_without_site_flag_is_a_clear_error(
        self, two_sites, monkeypatch, capsys, args
    ):
        _pipe(monkeypatch, MARKDOWN)
        result = main(args)
        assert result == 1
        assert "--site" in capsys.readouterr().out
        two_sites.assert_not_called()


# --- publish - ---


class TestPublishDash:
    def test_markdown_comes_from_stdin(self, client, monkeypatch):
        _pipe(monkeypatch, MARKDOWN)
        result = main(["publish", "-"])
        assert result == 0
        payload = _payload(client)
        assert payload["title"] == "From Stdin"
        assert payload["status"] == "draft"

    def test_multiple_sites_without_site_flag_is_a_clear_error(
        self, two_sites, monkeypatch, capsys
    ):
        _pipe(monkeypatch, MARKDOWN)
        result = main(["publish", "-"])
        assert result == 1
        assert "--site" in capsys.readouterr().out
        two_sites.assert_not_called()
