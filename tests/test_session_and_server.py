import asyncio
import socket
from pathlib import Path
from unittest.mock import patch

from ghostshell.config.settings import Settings
from ghostshell.core.client import Client
from ghostshell.core.server import Server
from ghostshell.utils.server_handlers import handle_client_specific


def test_settings_reconnect_interval_env(monkeypatch) -> None:
    assert Settings(_env_file=None).reconnect_interval == 5.0
    monkeypatch.setenv("RECONNECT_INTERVAL", "2.5")
    assert Settings(_env_file=None).reconnect_interval == 2.5


def test_server_close_preserves_listening_socket() -> None:
    srv = Server("127.0.0.1", 0)
    srv.socket.bind(("127.0.0.1", 0))
    srv.socket.listen(1)
    s1, s2 = socket.socketpair()
    try:
        srv.close(s1)
        assert s1.fileno() == -1
        assert srv.socket.fileno() != -1
    finally:
        s2.close()
        srv.shutdown()


def test_prune_dead_sessions_removes_disconnected_peer() -> None:
    srv = Server("127.0.0.1", 0)
    srv_sock, cli_sock = socket.socketpair()
    srv.clients["1"] = {
        "socket": srv_sock,
        "address": ("127.0.0.1", 12345),
        "pwd": "/tmp",
        "hostname": "host1",
        "username": "user1",
    }
    srv.active_session_id = "1"

    # Peer drops abruptly
    cli_sock.close()
    removed = srv.prune_dead_sessions()

    assert removed == ["1"]
    assert "1" not in srv.clients
    assert srv.active_session_id is None
    srv.shutdown()


def test_cd_updates_active_session_pwd(tmp_path: Path) -> None:
    srv = Server("127.0.0.1", 0)
    srv_sock, cli_sock = socket.socketpair()
    srv.clients["1"] = {
        "socket": srv_sock,
        "address": ("127.0.0.1", 12345),
        "pwd": "/initial",
        "hostname": "host1",
        "username": "user1",
    }
    srv.active_session_id = "1"

    cli = Client("127.0.0.1", 0, no_stdout=True)
    cli.socket = cli_sock

    target_dir = tmp_path / "subdir"
    target_dir.mkdir()

    import threading

    orig_cwd = Path.cwd()

    def handle_once() -> None:
        req = cli.read_json(cli.socket)
        cli._handle_client_specific_commands(req["content"])

    t = threading.Thread(target=handle_once)
    t.start()
    try:
        asyncio.run(handle_client_specific(srv, srv_sock, f"cd {target_dir}"))
        t.join(timeout=5)
        assert srv.clients["1"]["pwd"] == str(target_dir.resolve())
    finally:
        import os

        os.chdir(orig_cwd)
        srv.shutdown()
        cli_sock.close()


def test_dead_client_pruned_on_command_failure() -> None:
    srv = Server("127.0.0.1", 0)
    srv_sock, cli_sock = socket.socketpair()
    srv.clients["1"] = {
        "socket": srv_sock,
        "address": ("127.0.0.1", 12345),
        "pwd": "/initial",
        "hostname": "host1",
        "username": "user1",
    }
    srv.active_session_id = "1"

    cli_sock.close()
    with patch.object(srv, "read_json", return_value={}):
        asyncio.run(handle_client_specific(srv, srv_sock, "pwd"))

    assert "1" not in srv.clients
    assert srv.active_session_id is None
    srv.shutdown()


def test_cd_tilde_expands_home(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    srv = Server("127.0.0.1", 0)
    srv_sock, cli_sock = socket.socketpair()
    srv.clients["1"] = {
        "socket": srv_sock,
        "address": ("127.0.0.1", 12345),
        "pwd": "/initial",
        "hostname": "host1",
        "username": "user1",
    }
    srv.active_session_id = "1"
    cli = Client("127.0.0.1", 0, no_stdout=True)
    cli.socket = cli_sock

    import os
    import threading

    orig_cwd = Path.cwd()
    t = threading.Thread(
        target=lambda: cli._handle_client_specific_commands(
            cli.read_json(cli.socket)["content"]
        )
    )
    t.start()
    try:
        asyncio.run(handle_client_specific(srv, srv_sock, "cd ~"))
        t.join(timeout=5)
        assert srv.clients["1"]["pwd"] == str(tmp_path.resolve())
    finally:
        os.chdir(orig_cwd)
        srv.shutdown()
        cli_sock.close()
