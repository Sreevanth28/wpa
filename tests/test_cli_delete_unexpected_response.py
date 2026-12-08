from argparse import Namespace

from wpa import cli


def test_post_delete_unexpected_response_returns_1_and_writes_stderr(monkeypatch, capsys):
    monkeypatch.setattr(cli.WPApiClient, "from_config", lambda site_name=None, debug=False: object())
    monkeypatch.setattr(cli, "delete_post", lambda *a, **k: {"status": "weird"})

    args = Namespace(id=123, force=True, site=None, debug=False)
    rc = cli._do_post_delete(args)

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "Error: unexpected response from WordPress:" in captured.err


def test_page_delete_unexpected_response_returns_1_and_writes_stderr(monkeypatch, capsys):
    monkeypatch.setattr(cli.WPApiClient, "from_config", lambda site_name=None, debug=False: object())
    monkeypatch.setattr(cli, "delete_page", lambda *a, **k: {"status": "weird"})

    args = Namespace(id=123, force=True, site=None, debug=False)
    rc = cli._do_page_delete(args)

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "Error: unexpected response from WordPress:" in captured.err


def test_user_delete_unexpected_response_returns_1_and_writes_stderr(monkeypatch, capsys):
    monkeypatch.setattr(cli.WPApiClient, "from_config", lambda site_name=None, debug=False: object())
    monkeypatch.setattr(cli, "delete_user", lambda *a, **k: {"status": "weird"})

    args = Namespace(id=123, reassign=None, site=None, debug=False)
    rc = cli._do_user_delete(args)

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "Error: unexpected response from WordPress:" in captured.err


def test_comment_delete_unexpected_response_returns_1_and_writes_stderr(monkeypatch, capsys):
    monkeypatch.setattr(cli.WPApiClient, "from_config", lambda site_name=None, debug=False: object())
    monkeypatch.setattr(cli, "delete_comment", lambda *a, **k: {"status": "weird"})

    args = Namespace(id=123, force=True, site=None, debug=False)
    rc = cli._do_comment_delete(args)

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "Error: unexpected response from WordPress:" in captured.err


def test_term_delete_unexpected_response_returns_1_and_writes_stderr(monkeypatch, capsys):
    monkeypatch.setattr(cli.WPApiClient, "from_config", lambda site_name=None, debug=False: object())
    monkeypatch.setattr(cli, "delete_term", lambda *a, **k: {"status": "weird"})

    args = Namespace(id=123, taxonomy="category", site=None, debug=False)
    rc = cli._do_term_delete(args)

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "Error: unexpected response from WordPress:" in captured.err