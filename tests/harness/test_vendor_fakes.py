"""Self-tests for the vendor fakes: each fake must produce the vendor's wire behavior for
every scenario, over real loopback HTTP or a real subprocess. No adapter interfaces here.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from tests.harness.vendor_fakes import (
    BLADEBRO_ARGV,
    FARA_ARGV,
    HttpFake,
    ProcessFake,
)

URL = "https://example.com/io-uring"


def http(url: str, timeout: float = 3.0, method: str = "GET",
         body: bytes | None = None, headers: dict[str, str] | None = None):
    request = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers.items()), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers.items()), exc.read()


def bladebro_argv() -> list[str]:
    return [part.format(url=URL) for part in BLADEBRO_ARGV]


def fara_argv(output_folder: str) -> list[str]:
    return [part.format(url=URL, output_folder=output_folder) for part in FARA_ARGV]


class SearxngFakeTest(unittest.TestCase):
    def test_success_is_json_on_the_search_route(self):
        with HttpFake("searxng", "success") as fake:
            self.assertIn("127.0.0.1", fake.url("/search"))
            status, headers, body = http(fake.url("/search?q=io_uring&format=json"))
            self.assertEqual(status, 200)
            self.assertIn("application/json", headers["Content-Type"])
            payload = json.loads(body)
            self.assertEqual(len(payload["results"]), 3)
            request = fake.requests[-1]
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.path, "/search")
            self.assertEqual(request.form()["format"], ["json"])

    def test_empty_is_a_served_empty_result_set(self):
        with HttpFake("searxng", "empty") as fake:
            _, _, body = http(fake.url("/search?q=zzz&format=json"))
            self.assertEqual(json.loads(body)["results"], [])

    def test_malformed_is_served_but_does_not_parse(self):
        with HttpFake("searxng", "malformed") as fake:
            status, _, body = http(fake.url("/search?q=x&format=json"))
            self.assertEqual(status, 200)
            with self.assertRaises(json.JSONDecodeError):
                json.loads(body)

    def test_429_carries_retry_after(self):
        with HttpFake("searxng", "http_4xx") as fake:
            status, headers, body = http(fake.url("/search?q=x&format=json"))
            self.assertEqual(status, 429)
            self.assertEqual(headers["Retry-After"], "120")
            self.assertIn("error", json.loads(body))

    def test_502_is_html_not_json(self):
        with HttpFake("searxng", "http_5xx") as fake:
            status, headers, body = http(fake.url("/search?q=x&format=json"))
            self.assertEqual(status, 502)
            self.assertIn("text/html", headers["Content-Type"])
            self.assertIn(b"502 Bad Gateway", body)

    def test_timeout_is_a_client_side_timeout(self):
        with HttpFake("searxng", "timeout") as fake:
            with self.assertRaises(TimeoutError):
                http(fake.url("/search?q=x&format=json"), timeout=0.3)

    def test_transport_failure_is_connection_refused(self):
        fake = HttpFake("searxng", "transport_failure")
        with self.assertRaises(urllib.error.URLError) as caught:
            http(fake.url("/search?q=x&format=json"), timeout=2.0)
        self.assertNotIsInstance(caught.exception, urllib.error.HTTPError)
        self.assertEqual(fake.requests, ())


class FirecrawlFakeTest(unittest.TestCase):
    def test_success_is_a_scrape_post_with_markdown(self):
        with HttpFake("firecrawl", "success") as fake:
            payload = json.dumps({"url": URL, "formats": ["markdown"], "timeout": 90000})
            status, headers, body = http(fake.url("/v1/scrape"), method="POST",
                                         body=payload.encode(),
                                         headers={"Content-Type": "application/json"})
            self.assertEqual(status, 200)
            self.assertIn("X-Firecrawl-Version", headers)
            data = json.loads(body)
            self.assertTrue(data["success"])
            self.assertGreater(len(data["data"]["markdown"]), 200)
            self.assertEqual(fake.requests[-1].json(), json.loads(payload))

    def test_scrape_route_is_post_only(self):
        with HttpFake("firecrawl", "success") as fake:
            status, _, body = http(fake.url("/v1/scrape"))
            self.assertEqual(status, 405)
            self.assertIn("Method Not Allowed", body.decode())

    def test_blocked_payload_is_a_short_interstitial(self):
        with HttpFake("firecrawl", "blocked") as fake:
            _, _, body = http(fake.url("/v1/scrape"), method="POST", body=b"{}",
                              headers={"Content-Type": "application/json"})
            self.assertLess(len(json.loads(body)["data"]["markdown"]), 200)

    def test_empty_payload_has_empty_markdown(self):
        with HttpFake("firecrawl", "empty") as fake:
            _, _, body = http(fake.url("/v1/scrape"), method="POST", body=b"{}",
                              headers={"Content-Type": "application/json"})
            self.assertEqual(json.loads(body)["data"]["markdown"], "")

    def test_malformed_is_served_but_does_not_parse(self):
        with HttpFake("firecrawl", "malformed") as fake:
            status, _, body = http(fake.url("/v1/scrape"), method="POST", body=b"{}",
                                   headers={"Content-Type": "application/json"})
            self.assertEqual(status, 200)
            with self.assertRaises(json.JSONDecodeError):
                json.loads(body)

    def test_400_and_502_are_error_envelopes(self):
        for scenario, expected in (("http_4xx", 400), ("http_5xx", 502)):
            with HttpFake("firecrawl", scenario) as fake:
                status, _, body = http(fake.url("/v1/scrape"), method="POST", body=b"{}",
                                       headers={"Content-Type": "application/json"})
                self.assertEqual(status, expected)
                data = json.loads(body)
                self.assertFalse(data["success"])
                self.assertTrue(data["error"])

    def test_timeout_is_a_client_side_timeout(self):
        with HttpFake("firecrawl", "timeout") as fake:
            with self.assertRaises(TimeoutError):
                http(fake.url("/v1/scrape"), method="POST", body=b"{}", timeout=0.3)

    def test_transport_failure_is_connection_refused(self):
        fake = HttpFake("firecrawl", "transport_failure")
        with self.assertRaises(urllib.error.URLError) as caught:
            http(fake.url("/v1/scrape"), method="POST", body=b"{}", timeout=2.0)
        self.assertNotIsInstance(caught.exception, urllib.error.HTTPError)


class BladebroFakeTest(unittest.TestCase):
    def _run(self, scenario: str, timeout: float = 10.0):
        fake = ProcessFake("bladebro", scenario)
        return fake, fake.run(bladebro_argv(), timeout=timeout)

    def test_success_prints_ok_json_and_text(self):
        _, proc = self._run("success")
        self.assertEqual(proc.returncode, 0)
        match = re.search(r'\{.*"ok".*\}', proc.stdout, re.S)
        self.assertIsNotNone(match)
        assert match is not None
        body = json.loads(match.group(0))
        self.assertTrue(body["ok"])
        self.assertFalse(body["is_error"])
        self.assertGreater(len(body["text"]), 200)

    def test_empty_stdout_has_no_json(self):
        _, proc = self._run("empty")
        self.assertIsNone(re.search(r'\{.*"ok".*\}', proc.stdout, re.S))

    def test_malformed_stdout_matches_but_does_not_parse(self):
        _, proc = self._run("malformed")
        match = re.search(r'\{.*"ok".*\}', proc.stdout, re.S)
        self.assertIsNotNone(match)
        assert match is not None
        with self.assertRaises(json.JSONDecodeError):
            json.loads(match.group(0))

    def test_4xx_and_5xx_exit_codes(self):
        _, proc4 = self._run("http_4xx")
        self.assertEqual(proc4.returncode, 4)
        self.assertIn("403", proc4.stderr)
        _, proc5 = self._run("http_5xx")
        self.assertEqual(proc5.returncode, 5)
        self.assertIn("502", proc5.stderr)

    def test_transport_failure_is_a_transport_error(self):
        _, proc = self._run("transport_failure")
        self.assertEqual(proc.returncode, 255)
        self.assertIn("Connection refused", proc.stderr)
        self.assertEqual(proc.stdout, "")

    def test_timeout_is_killed_by_the_caller(self):
        fake = ProcessFake("bladebro", "timeout")
        with self.assertRaises(subprocess.TimeoutExpired):
            fake.run(bladebro_argv(), timeout=0.5)


class FaraFakeTest(unittest.TestCase):
    def test_dump_writes_markdown_and_landed_url(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            markdown = Path(tmp) / "page.md"
            fake = ProcessFake("fara", "success")
            proc = fake.run(
                fara_argv(tmp), timeout=10.0,
                extra_env={"FARA_DUMP_MARKDOWN": str(markdown)},
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("Final Answer:", proc.stdout)
            data = json.loads((Path(tmp) / "data_point.json").read_text(encoding="utf-8"))
            self.assertEqual(data["solver_log"]["status"], "complete")
            self.assertTrue(data["solver_log"]["outcome"]["answer"])
            events = (Path(tmp) / "solver_log" / "events.jsonl").read_text(encoding="utf-8")
            self.assertGreaterEqual(events.count('"type": "action"'), 1)
            self.assertTrue(markdown.is_file())
            self.assertGreater(len(markdown.read_text(encoding="utf-8")), 200)
            landed = Path(str(markdown) + ".url").read_text(encoding="utf-8").strip()
            self.assertEqual(landed, "https://example.com/product")

    def test_no_markdown_variant_produces_no_document(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            markdown = Path(tmp) / "page.md"
            fake = ProcessFake("fara", "no_markdown")
            proc = fake.run(
                fara_argv(tmp), timeout=10.0,
                extra_env={"FARA_DUMP_MARKDOWN": str(markdown)},
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("Final Answer:", proc.stdout)
            self.assertFalse(markdown.exists())

    def test_waiting_variant_asks_the_user(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            fake = ProcessFake("fara", "waiting")
            proc = fake.run(fara_argv(tmp), timeout=10.0)
            self.assertEqual(proc.returncode, 0)
            self.assertIn("Fara asks:", proc.stdout)

    def test_empty_variant_writes_nothing(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            fake = ProcessFake("fara", "empty")
            proc = fake.run(fara_argv(tmp), timeout=10.0)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")
            self.assertFalse((Path(tmp) / "data_point.json").exists())

    def test_malformed_variant_writes_unparseable_data_point(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            fake = ProcessFake("fara", "malformed")
            proc = fake.run(fara_argv(tmp), timeout=10.0)
            self.assertEqual(proc.returncode, 0)
            with self.assertRaises(json.JSONDecodeError):
                json.loads((Path(tmp) / "data_point.json").read_text(encoding="utf-8"))

    def test_4xx_and_5xx_exit_codes(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            fake4 = ProcessFake("fara", "http_4xx")
            proc4 = fake4.run(fara_argv(tmp), timeout=10.0)
            self.assertEqual(proc4.returncode, 4)
            self.assertIn("403", proc4.stderr)
            fake5 = ProcessFake("fara", "http_5xx")
            proc5 = fake5.run(fara_argv(tmp), timeout=10.0)
            self.assertEqual(proc5.returncode, 5)
            self.assertIn("503", proc5.stderr)

    def test_transport_failure_is_a_missing_binary_error(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            fake = ProcessFake("fara", "transport_failure")
            proc = fake.run(fara_argv(tmp), timeout=10.0)
            self.assertEqual(proc.returncode, 127)
            self.assertIn("command not found", proc.stderr)

    def test_timeout_is_killed_by_the_caller(self):
        with tempfile.TemporaryDirectory(prefix="fara_fake_") as tmp:
            fake = ProcessFake("fara", "timeout")
            with self.assertRaises(subprocess.TimeoutExpired):
                fake.run(fara_argv(tmp), timeout=0.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
