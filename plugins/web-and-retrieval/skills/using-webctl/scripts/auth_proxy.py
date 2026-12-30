"""
Local proxy that injects Proxy-Authorization header for authenticated proxies.

Solves: Chromium fails HTTPS CONNECT tunnels through proxies requiring auth,
even when credentials are provided via Playwright's proxy config.

Usage: Import get_local_proxy_url() and pass result to Playwright's proxy config.
"""

import base64
import errno
import os
import socket
import sys
import threading
from urllib.parse import unquote, urlparse

_proxy_server = None
_proxy_thread = None
_local_port = 18080


def get_local_proxy_url():
    """
    Get URL for the local auth-injecting proxy.
    
    Returns:
        str: Local proxy URL if upstream requires auth, else upstream URL directly.
        None: If no proxy configured.
    """
    proxy_url = os.environ.get("HTTP_PROXY") or os.environ.get("HTTPS_PROXY")
    if not proxy_url:
        return None
    
    parsed = urlparse(proxy_url)
    if not parsed.username:
        # No auth needed, use upstream directly
        return proxy_url
    
    # Auth required - start local proxy
    port = start_auth_proxy()
    return f"http://127.0.0.1:{port}"


def start_auth_proxy():
    """Start the local auth-injecting proxy if not already running.
    
    Returns the port it listens on: _local_port, or a free one if that is taken.
    """
    global _proxy_server, _proxy_thread
    
    if _proxy_server is not None:
        return _proxy_server.getsockname()[1]  # Already running
    
    proxy_url = os.environ.get("HTTP_PROXY") or os.environ.get("HTTPS_PROXY")
    parsed = urlparse(proxy_url)
    
    credentials = f"{unquote(parsed.username)}:{unquote(parsed.password or '')}"
    auth_header = f"Basic {base64.b64encode(credentials.encode()).decode()}"
    upstream_host = parsed.hostname
    upstream_port = parsed.port
    
    def handle_client(client_sock):
        """Handle a single client connection with auth injection."""
        proxy_sock = None
        try:
            # Read request until headers complete
            data = b""
            while b"\r\n\r\n" not in data:
                chunk = client_sock.recv(4096)
                if not chunk:
                    return
                data += chunk
            
            # Connect to upstream proxy
            proxy_sock = socket.socket()
            proxy_sock.settimeout(30)
            proxy_sock.connect((upstream_host, upstream_port))
            
            # Inject Proxy-Authorization if missing
            if b"Proxy-Authorization:" not in data:
                parts = data.split(b"\r\n\r\n", 1)
                headers = parts[0] + f"\r\nProxy-Authorization: {auth_header}".encode()
                data = headers + b"\r\n\r\n"
                if len(parts) > 1:
                    data += parts[1]
            
            # Forward to upstream
            proxy_sock.sendall(data)
            # The timeout covers connecting only: an open tunnel may sit idle
            proxy_sock.settimeout(None)
            
            # Relay both ways at once. The response is passed through whatever
            # its status, and a request body may still be on its way.
            def forward(src, dst):
                try:
                    while True:
                        d = src.recv(4096)
                        if not d:
                            break
                        dst.sendall(d)
                except OSError:
                    pass
            
            upload = threading.Thread(target=forward, args=(client_sock, proxy_sock), daemon=True)
            upload.start()
            forward(proxy_sock, client_sock)
            # Upstream is done: end the client's stream, which also unblocks upload
            client_sock.shutdown(socket.SHUT_RDWR)
            upload.join()
                
        except Exception:
            pass
        finally:
            try:
                client_sock.close()
            except Exception:
                pass
            try:
                if proxy_sock:
                    proxy_sock.close()
            except Exception:
                pass
    
    # Bind and listen here, so the port accepts connections once we return
    try:
        server = socket.create_server(("127.0.0.1", _local_port), backlog=10)
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        server = socket.create_server(("127.0.0.1", 0), backlog=10)
        print(f"auth_proxy: port {_local_port} is taken, using "
              f"{server.getsockname()[1]}", file=sys.stderr)
    _proxy_server = server
    
    def serve():
        """Accept and dispatch client connections."""
        while True:
            try:
                client, _ = server.accept()
                threading.Thread(target=handle_client, args=(client,), daemon=True).start()
            except Exception:
                break
    
    _proxy_thread = threading.Thread(target=serve, daemon=True)
    _proxy_thread.start()
    return server.getsockname()[1]


def stop_auth_proxy():
    """Stop the local auth proxy."""
    global _proxy_server, _proxy_thread
    if _proxy_server:
        try:
            _proxy_server.close()
        except Exception:
            pass
        _proxy_server = None
        _proxy_thread = None
