"""Self-tests for the loopback origin: it must be real HTTP, record everything, and fail
the way real transports fail. These tests are equipment checks, not adapter tests.
"""

from __future__ import annotations

import http.client
import threading
import time
import unittest
import urllib.error
import urllib.request

from tests.harness.origin import LOOPBACK, Origin, refused_url


def fetch(url: str, timeout: float = 3.0, method: str = "GET",
          body: bytes | None = None, headers: dict[str, str] | None = None):
    request = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers.items()), response.read()
    except urllib.error.HTTPError as exc:  # 4xx/5xx are responses, not transport failures
        return exc.code, dict(exc.headers.items()), exc.read()


class OriginTest(unittest.TestCase):
    def test_binds_loopback_ephemeral_port(self):
        with Origin() as origin:
            self.assertEqual(origin.address[0], LOOPBACK)
            self.assertGreater(origin.port, 0)
            self.assertTrue(origin.url().startswith("http://127.0.0.1:"))
            self.assertTrue(origin.url("/page?q=1").endswith("/page?q=1"))

    def test_serves_body_content_type_and_custom_headers(self):
        with Origin() as origin:
            origin.respond("GET", "/page", 200, b"hello", content_type="text/plain",
                           headers={"X-Origin": "ladder"})
            status, headers, body = fetch(origin.url("/page"))
            self.assertEqual(status, 200)
            self.assertEqual(body, b"hello")
            self.assertEqual(headers["Content-Type"], "text/plain")
            self.assertEqual(headers["X-Origin"], "ladder")
            request = origin.requests[-1]
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.path, "/page")
            self.assertEqual(request.query, "")

    def test_query_is_recorded_but_never_matched(self):
        with Origin() as origin:
            origin.respond("GET", "/search", body=b"{}", content_type="application/json")
            fetch(origin.url("/search?q=io_uring&format=json&pageno=2"))
            request = origin.requests[-1]
            self.assertEqual(request.path, "/search")
            self.assertEqual(request.form(), {"q": ["io_uring"], "format": ["json"],
                                              "pageno": ["2"]})

    def test_post_body_is_read_and_parseable(self):
        with Origin() as origin:
            origin.respond("POST", "/v1/scrape", body=b'{"ok": true}',
                           content_type="application/json")
            payload = b'{"url": "https://example.com/a", "formats": ["markdown"]}'
            status, _, body = fetch(origin.url("/v1/scrape"), method="POST", body=payload,
                                    headers={"Content-Type": "application/json"})
            self.assertEqual(status, 200)
            self.assertEqual(body, b'{"ok": true}')
            request = origin.requests[-1]
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.json(), {"url": "https://example.com/a",
                                               "formats": ["markdown"]})

    def test_head_returns_headers_without_body(self):
        with Origin() as origin:
            origin.respond("HEAD", "/page", 200, b"ignored")
            status, headers, body = fetch(origin.url("/page"), method="HEAD")
            self.assertEqual(status, 200)
            self.assertEqual(body, b"")
            self.assertEqual(headers["Content-Length"], "7")

    def test_unrouted_request_is_404(self):
        with Origin() as origin:
            status, _, body = fetch(origin.url("/missing"))
            self.assertEqual(status, 404)
            self.assertEqual(body, b"not routed")

    def test_500_route_is_a_response_not_a_transport_failure(self):
        with Origin() as origin:
            origin.respond("GET", "/boom", 502, b"bad gateway", content_type="text/plain")
            status, _, body = fetch(origin.url("/boom"))
            self.assertEqual(status, 502)
            self.assertEqual(body, b"bad gateway")

    def test_delay_past_client_timeout_raises(self):
        with Origin() as origin:
            origin.respond("GET", "/slow", 200, b"late", delay=5.0)
            started = time.monotonic()
            with self.assertRaises(TimeoutError):  # client timeout, not a server response
                fetch(origin.url("/slow"), timeout=0.3)
            self.assertLess(time.monotonic() - started, 2.0,
                            "client should give up on its own timeout, not wait for the server")

    def test_abrupt_close_is_a_transport_error(self):
        with Origin() as origin:
            origin.respond("GET", "/drop", 200, b"never", abrupt=True)
            with self.assertRaises(http.client.RemoteDisconnected):
                fetch(origin.url("/drop"))

    def test_refused_port_is_transport_failure(self):
        with self.assertRaises(urllib.error.URLError) as caught:
            fetch(refused_url() + "/anything", timeout=2.0)
        self.assertNotIsInstance(caught.exception, urllib.error.HTTPError)

    def test_parallel_clients_are_all_recorded(self):
        with Origin() as origin:
            origin.respond("GET", "/p", body=b"ok")
            errors: list[BaseException] = []

            def hit(index: int) -> None:
                try:
                    fetch(origin.url("/p?i=%d" % index))
                except BaseException as exc:  # pragma: no cover - surfaced below
                    errors.append(exc)

            threads = [threading.Thread(target=hit, args=(i,)) for i in range(8)]
            # Started inside the with-block, so the server is alive for every request.
            for thread in threads:
                thread.start()
            self.assertTrue(origin.wait_requests(8, timeout=5.0))
            for thread in threads:
                thread.join(timeout=5.0)
            self.assertEqual(errors, [])
            self.assertEqual(len(origin.requests), 8)
            self.assertEqual(sorted(r.form()["i"][0] for r in origin.requests),
                             sorted(str(i) for i in range(8)))

    def test_wait_returns_false_on_bound_timeout(self):
        with Origin() as origin:
            self.assertFalse(origin.wait_requests(1, timeout=0.05))

    def test_close_is_idempotent(self):
        origin = Origin().start()
        origin.close()
        origin.close()
        with self.assertRaises(RuntimeError):
            origin.url()


if __name__ == "__main__":
    unittest.main(verbosity=2)
