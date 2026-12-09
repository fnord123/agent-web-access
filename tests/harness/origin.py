"""A real loopback HTTP origin for fetch-path and browser-path tests.

This is equipment, not a mock: it binds 127.0.0.1 on an ephemeral port and speaks HTTP via
http.server, so the code under test exercises its real socket and HTTP stack. It knows
nothing about web_access or any adapter interface.

    with Origin() as origin:
        origin.respond("GET", "/page", status=200, body=b"hello", content_type="text/plain")
        assert urllib.request.urlopen(origin.url("/page")).read() == b"hello"
        assert origin.requests[-1].path == "/page"

Routes are matched by exact (method, path); the query string is recorded but never matched,
so one route can serve every query. Unrouted requests get the configured default (404).
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

LOOPBACK = "127.0.0.1"


@dataclass(frozen=True)
class Request:
    """One request as the origin received it."""

    method: str
    path: str
    query: str
    headers: dict[str, str]
    body: bytes

    def json(self) -> object:
        return json.loads(self.body.decode("utf-8"))

    def form(self) -> dict[str, list[str]]:
        return parse_qs(self.query, keep_blank_values=True)


@dataclass(frozen=True)
class Route:
    status: int = 200
    body: bytes = b""
    content_type: str = "text/plain; charset=utf-8"
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0.0
    abrupt: bool = False


class _OriginHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - base API name
        pass  # silence the default access log

    def _serve(self) -> None:
        origin: Origin = getattr(self.server, "origin")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        body = self.rfile.read(length) if length > 0 else b""
        parts = urlsplit(self.path)
        origin._record(
            Request(self.command, parts.path, parts.query, dict(self.headers.items()), body)
        )
        route = origin._route_for(self.command, parts.path)
        self.close_connection = True
        try:
            if route.delay:
                time.sleep(route.delay)
            if route.abrupt:
                return  # drop the connection before any status line
            self.send_response(route.status)
            self.send_header("Content-Type", route.content_type)
            self.send_header("Content-Length", str(len(route.body)))
            for name, value in route.headers.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(route.body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self) -> None:
        self._serve()

    def do_HEAD(self) -> None:
        self._serve()

    def do_POST(self) -> None:
        self._serve()

    def do_PUT(self) -> None:
        self._serve()

    def do_DELETE(self) -> None:
        self._serve()


class Origin:
    """A threaded HTTP origin bound to 127.0.0.1:0."""

    def __init__(self, default_status: int = 404, default_body: bytes = b"not routed") -> None:
        self._routes: dict[tuple[str, str], Route] = {}
        self._default = Route(default_status, default_body)
        self._requests: list[Request] = []
        self._cond = threading.Condition()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # -- configuration -------------------------------------------------------------
    def respond(
        self,
        method: str,
        path: str,
        status: int = 200,
        body: bytes | str = b"",
        content_type: str = "text/plain; charset=utf-8",
        headers: dict[str, str] | None = None,
        delay: float = 0.0,
        abrupt: bool = False,
    ) -> Route:
        """Register (or replace) a route. Returns the frozen route for inspection."""
        if isinstance(body, str):
            body = body.encode("utf-8")
        route = Route(status, body, content_type, dict(headers or {}), delay, abrupt)
        self._routes[(method.upper(), path)] = route
        return route

    # -- lifecycle -----------------------------------------------------------------
    def start(self) -> "Origin":
        if self._server is not None:
            raise RuntimeError("origin already started")
        server = ThreadingHTTPServer((LOOPBACK, 0), _OriginHandler)
        server.daemon_threads = True
        server.origin = self  # type: ignore[attr-defined]
        self._server = server
        # Poll fast so close() does not inherit serve_forever's default 0.5s tick.
        self._thread = threading.Thread(
            target=lambda: server.serve_forever(poll_interval=0.01),
            name="origin", daemon=True)
        self._thread.start()
        # serve_forever() is running; the socket is already bound, so no wait is needed.
        return self

    @property
    def port(self) -> int:
        if self._server is None:
            raise RuntimeError("origin not started")
        return self._server.server_address[1]

    @property
    def address(self) -> tuple[str, int]:
        if self._server is None:
            raise RuntimeError("origin not started")
        return (LOOPBACK, self.port)

    def url(self, path: str = "/") -> str:
        if self._server is None:
            raise RuntimeError("origin not started")
        if not path.startswith("/"):
            path = "/" + path
        return "http://%s:%d%s" % (LOOPBACK, self.port, path)

    def close(self) -> None:
        if self._server is None:
            return
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
            if self._thread.is_alive():
                raise RuntimeError("origin thread did not stop within 5s")
        self._server = None
        self._thread = None

    def __enter__(self) -> "Origin":
        return self.start()

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    # -- observation ---------------------------------------------------------------
    def _record(self, request: Request) -> None:
        with self._cond:
            self._requests.append(request)
            self._cond.notify_all()

    @property
    def requests(self) -> tuple[Request, ...]:
        with self._cond:
            return tuple(self._requests)

    def wait_requests(self, count: int, timeout: float = 5.0) -> bool:
        """Bounded wait for at least `count` recorded requests. Never sleeps fixed."""
        with self._cond:
            return self._cond.wait_for(lambda: len(self._requests) >= count, timeout)

    def _route_for(self, method: str, path: str) -> Route:
        return self._routes.get((method.upper(), path), self._default)


def refused_url() -> str:
    """A loopback URL on a port that was bound and closed: connect() gets ECONNREFUSED.

    Used to exercise transport-failure paths without touching any external network. The
    bind/close window is microseconds and the suite runs one process at a time, so the port
    is not realistically reclaimable by another listener.
    """
    import socket

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((LOOPBACK, 0))
        port = sock.getsockname()[1]
    finally:
        sock.close()
    return "http://%s:%d" % (LOOPBACK, port)
