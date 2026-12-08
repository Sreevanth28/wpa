from unittest.mock import MagicMock

from wpa import cli


def test_user_list_debug(monkeypatch):
    handler = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_do_user_list", handler)
    cli.main(["user", "list", "--debug"])
    args = handler.call_args.args[0]
    assert args.debug is True


def test_user_create_debug(monkeypatch):
    handler = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_do_user_create", handler)
    cli.main([
        "user", "create", "--username", "test",
        "--email", "test@example.com", "--debug"
    ])
    args = handler.call_args.args[0]
    assert args.debug is True


def test_user_update_debug(monkeypatch):
    handler = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_do_user_update", handler)
    cli.main(["user", "update", "1", "--debug"])
    args = handler.call_args.args[0]
    assert args.debug is True


def test_user_delete_debug(monkeypatch):
    handler = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_do_user_delete", handler)
    cli.main(["user", "delete", "1", "--debug"])
    args = handler.call_args.args[0]
    assert args.debug is True


def test_publish_debug(monkeypatch):
    handler = MagicMock(return_value=0)
    monkeypatch.setattr(cli, "_do_publish", handler)
    cli.main(["publish", "test.md", "--debug"])
    args = handler.call_args.args[0]
    assert args.debug is True