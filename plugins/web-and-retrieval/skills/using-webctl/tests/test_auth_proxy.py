"""auth_proxy.py against a fake upstream proxy on 127.0.0.1."""
import base64
import importlib.util
import socket
import threading
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name + "_under_test", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def proxied(monkeypatch):
    """start(handler, userinfo) -> client socket connected through the auth proxy."""
    ap = _load("auth_proxy")
    ap._local_port = _free_port()
    opened = []

    def start(handler, userinfo="u:p"):
        srv = socket.create_server(("127.0.0.1", 0))
        opened.append(srv)

        def serve():
            conn, _ = srv.accept()
            with conn:
                handler(conn)

        threading.Thread(target=serve, daemon=True).start()
        monkeypatch.setenv("HTTP_PROXY", f"http://{userinfo}@127.0.0.1:{srv.getsockname()[1]}")
        ap.get_local_proxy_url()
        for _ in range(100):
            try:
                c = socket.create_connection(("127.0.0.1", ap._local_port), timeout=5)
                break
            except ConnectionRefusedError:
                time.sleep(0.01)
        opened.append(c)
        return c

    yield start
    ap.stop_auth_proxy()
    for s in opened:
        s.close()


def _read_all(sock):
    out = b""
    while chunk := sock.recv(65536):
        out += chunk
    return out


def test_non_200_body_is_not_truncated(proxied):
    def upstream(conn):
        conn.recv(65536)
        conn.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Length: 6\r\n\r\n")
        time.sleep(0.2)
        conn.sendall(b"abcdef")

    c = proxied(upstream)
    c.sendall(b"GET http://x/ HTTP/1.1\r\nHost: x\r\n\r\n")
    assert _read_all(c).endswith(b"abcdef")


def test_request_body_after_headers_is_forwarded(proxied):
    def upstream(conn):
        data = b""
        while not data.endswith(b"BODY"):
            chunk = conn.recv(65536)
            if not chunk:
                return
            data += chunk
        conn.sendall(b"HTTP/1.1 200 OK\r\n\r\ngot")

    c = proxied(upstream)
    c.sendall(b"POST http://x/ HTTP/1.1\r\nContent-Length: 4\r\n\r\n")
    time.sleep(0.2)
    c.sendall(b"BODY")
    assert _read_all(c).endswith(b"got")


def test_percent_encoded_password_is_decoded(proxied):
    seen = []

    def upstream(conn):
        seen.append(conn.recv(65536))
        conn.sendall(b"HTTP/1.1 200 OK\r\n\r\n")

    c = proxied(upstream, "u:p%40ss")
    c.sendall(b"CONNECT x:443 HTTP/1.1\r\n\r\n")
    _read_all(c)
    assert base64.b64encode(b"u:p@ss") in seen[0]


def test_idle_tunnel_has_no_read_timeout(proxied, monkeypatch):
    timeouts = []
    real = socket.socket.settimeout

    def spy(self, value):
        timeouts.append(value)
        real(self, value)

    def upstream(conn):
        conn.recv(65536)
        conn.sendall(b"HTTP/1.1 200 OK\r\n\r\n")

    c = proxied(upstream)
    monkeypatch.setattr(socket.socket, "settimeout", spy)
    c.sendall(b"CONNECT x:443 HTTP/1.1\r\n\r\n")
    _read_all(c)
    assert timeouts and timeouts[-1] is None


def test_setup_fails_when_patch_cannot_be_applied(monkeypatch, tmp_path):
    setup = _load("setup_webctl")
    (tmp_path / "session_manager.py").write_text("something else\n")
    real_path = setup.Path
    monkeypatch.setattr(setup, "run", lambda *a, **k: True)
    monkeypatch.setattr(setup, "Path", lambda p: tmp_path if "dist-packages" in str(p) else real_path(p))
    assert setup.main() == 1


# The context block of webctl 0.4.2 daemon/session_manager.py, and the older single call
TWO_BRANCH = '''class M:
    async def create_session(self, browser, storage_state, mode):
        cfg = WebctlConfig.load()
        if mode == "unattended" and cfg.mobile_emulation:
            # Mobile emulation: cleaner pages, fewer ads, simpler layouts
            device = self._playwright.devices["Pixel 7"]
            context = await browser.new_context(
                storage_state=storage_state,
                **device,
            )
        else:
            context = await browser.new_context(
                storage_state=storage_state, viewport={"width": 1280, "height": 720}
            )
'''
SINGLE = '''class M:
    async def create_session(self, browser, storage_state, mode):
        # Create context
        context = await browser.new_context(
            storage_state=storage_state, viewport={"width": 1280, "height": 720}
        )
'''


@pytest.mark.parametrize("source,calls", [(TWO_BRANCH, 2), (SINGLE, 1)])
def test_setup_patches_session_manager(monkeypatch, tmp_path, source, calls):
    setup = _load("setup_webctl")
    target = tmp_path / "session_manager.py"
    target.write_text(source)
    real_path = setup.Path
    monkeypatch.setattr(setup, "run", lambda *a, **k: True)
    monkeypatch.setattr(setup, "Path", lambda p: tmp_path if "dist-packages" in str(p) else real_path(p))
    assert setup.main() == 0
    patched = target.read_text()
    compile(patched, "session_manager.py", "exec")
    assert patched.count("proxy=proxy_config,") == calls
    assert patched.index("proxy_url = get_local_proxy_url()") < patched.index("new_context(")
    assert setup.main() == 0  # second run leaves it alone
    assert target.read_text() == patched


@pytest.fixture
def auth_env(monkeypatch):
    ap = _load("auth_proxy")
    monkeypatch.setenv("HTTP_PROXY", "http://u:p@127.0.0.1:9")
    yield ap
    ap.stop_auth_proxy()


def test_port_is_listening_on_return(auth_env, monkeypatch):
    auth_env._local_port = _free_port()
    # a server thread that has not been scheduled yet
    monkeypatch.setattr(auth_env.threading.Thread, "start", lambda self: None)
    auth_env.get_local_proxy_url()
    socket.create_connection(("127.0.0.1", auth_env._local_port), timeout=5).close()


def test_taken_port_does_not_hand_out_a_foreign_listener(auth_env):
    with socket.create_server(("127.0.0.1", 0)) as other:
        taken = other.getsockname()[1]
        auth_env._local_port = taken
        url = auth_env.get_local_proxy_url()
        port = int(url.rsplit(":", 1)[1])
        assert port != taken
        socket.create_connection(("127.0.0.1", port), timeout=5).close()
