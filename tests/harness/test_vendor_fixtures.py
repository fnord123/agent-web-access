"""Self-tests for the vendor fixtures: every scenario must exist, every referenced file must
exist, and each payload must carry the fields the vendor actually returns.
"""

from __future__ import annotations

import json
import re
import unittest
from typing import Any

from tests.fixtures import catalog


def loads_json(text: str) -> Any:
    return json.loads(text)


class ScenarioMatrixTest(unittest.TestCase):
    def test_every_vendor_covers_the_required_matrix(self):
        for vendor, scenarios in catalog.HTTP_SCENARIOS.items():
            missing = [s for s in catalog.REQUIRED_SCENARIOS if s not in scenarios]
            self.assertEqual(missing, [], "%s is missing %s" % (vendor, missing))
        for vendor, scenarios in catalog.PROCESS_SCENARIOS.items():
            missing = [s for s in catalog.REQUIRED_SCENARIOS if s not in scenarios]
            self.assertEqual(missing, [], "%s is missing %s" % (vendor, missing))

    def test_every_referenced_fixture_exists(self):
        for scenarios in catalog.HTTP_SCENARIOS.values():
            for scenario in scenarios.values():
                if scenario.fixture:
                    self.assertTrue(catalog.fixture_path(scenario.fixture).is_file(),
                                    scenario.fixture)
        for scenarios in catalog.PROCESS_SCENARIOS.values():
            for scenario in scenarios.values():
                for name in (scenario.stdout, scenario.stderr, scenario.data_point,
                             scenario.events, scenario.markdown):
                    if name:
                        self.assertTrue(catalog.fixture_path(name).is_file(), name)

    def test_timeout_scenarios_carry_a_delay(self):
        for vendor, scenarios in catalog.HTTP_SCENARIOS.items():
            self.assertGreater(scenarios["timeout"].delay, 1.0, vendor)
        for vendor, scenarios in catalog.PROCESS_SCENARIOS.items():
            self.assertGreater(scenarios["timeout"].hang, 1.0, vendor)


class SearxngFixtureTest(unittest.TestCase):
    def test_success_has_the_search_result_shape(self):
        body = loads_json(catalog.fixture_text("searxng/success.json"))
        self.assertIsInstance(body["results"], list)
        self.assertGreaterEqual(len(body["results"]), 3)
        for result in body["results"]:
            self.assertIsInstance(result["url"], str)
            self.assertTrue(result["url"].startswith("http"))
            self.assertIsInstance(result["title"], str)
            self.assertIsInstance(result["content"], str)

    def test_empty_payload_is_a_valid_empty_result_set(self):
        body = loads_json(catalog.fixture_text("searxng/empty.json"))
        self.assertEqual(body["results"], [])
        self.assertEqual(body["number_of_results"], 0)

    def test_malformed_payload_is_not_valid_json(self):
        with self.assertRaises(json.JSONDecodeError):
            loads_json(catalog.fixture_text("searxng/malformed.json.txt"))

    def test_rate_limit_is_4xx_with_retry_after(self):
        spec = catalog.HTTP_SCENARIOS["searxng"]["http_4xx"]
        self.assertEqual(spec.status, 429)
        self.assertEqual(spec.headers["Retry-After"], "120")
        self.assertIn("error", loads_json(catalog.fixture_text(spec.fixture)))

    def test_upstream_error_is_5xx_html(self):
        spec = catalog.HTTP_SCENARIOS["searxng"]["http_5xx"]
        self.assertEqual(spec.status, 502)
        self.assertIn("text/html", spec.content_type)
        self.assertIn("502 Bad Gateway", catalog.fixture_text(spec.fixture))


class FirecrawlFixtureTest(unittest.TestCase):
    def test_success_carries_full_markdown(self):
        body = loads_json(catalog.fixture_text("firecrawl/success.json"))
        self.assertTrue(body["success"])
        markdown = body["data"]["markdown"]
        self.assertGreater(len(markdown), 200)
        self.assertTrue(markdown.lstrip().startswith("#"))

    def test_blocked_is_an_interstitial_shell(self):
        body = loads_json(catalog.fixture_text("firecrawl/blocked.json"))
        self.assertTrue(body["success"])
        self.assertLess(len(body["data"]["markdown"]), 200)
        self.assertIn("Checking your browser", body["data"]["markdown"])

    def test_empty_payload_has_no_markdown(self):
        body = loads_json(catalog.fixture_text("firecrawl/empty.json"))
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["markdown"], "")

    def test_malformed_payload_is_not_valid_json(self):
        with self.assertRaises(json.JSONDecodeError):
            loads_json(catalog.fixture_text("firecrawl/malformed.json.txt"))

    def test_4xx_and_5xx_are_vendor_error_envelopes(self):
        for scenario in ("http_4xx", "http_5xx"):
            body = loads_json(catalog.fixture_text(
                catalog.HTTP_SCENARIOS["firecrawl"][scenario].fixture))
            self.assertFalse(body["success"])
            self.assertIsInstance(body["error"], str)
            self.assertTrue(body["error"])


class BladebroFixtureTest(unittest.TestCase):
    def _json_line(self, text: str):
        match = re.search(r'\{.*"ok".*\}', text, re.S)
        return None if match is None else match.group(0)

    def test_success_prints_an_ok_json_document(self):
        text = catalog.fixture_text("bladebro/success.txt")
        payload = self._json_line(text)
        self.assertIsNotNone(payload)
        assert isinstance(payload, str)
        body = loads_json(payload)
        self.assertTrue(body["ok"])
        self.assertFalse(body["is_error"])
        self.assertGreater(len(body["text"]), 200)

    def test_empty_stdout_has_no_json(self):
        self.assertIsNone(self._json_line(catalog.fixture_text("bladebro/empty.txt")))

    def test_malformed_stdout_matches_the_regex_but_does_not_parse(self):
        payload = self._json_line(catalog.fixture_text("bladebro/malformed.txt"))
        self.assertIsNotNone(payload)
        assert isinstance(payload, str)
        with self.assertRaises(json.JSONDecodeError):
            loads_json(payload)

    def test_failure_stderr_names_the_failure(self):
        self.assertIn("403", catalog.fixture_text("bladebro/forbidden.txt"))
        self.assertIn("502", catalog.fixture_text("bladebro/bad_gateway.txt"))
        self.assertIn("Connection refused", catalog.fixture_text("bladebro/transport.txt"))

    def test_failure_exit_codes(self):
        scenarios = catalog.PROCESS_SCENARIOS["bladebro"]
        self.assertEqual(scenarios["http_4xx"].exit_code, 4)
        self.assertEqual(scenarios["http_5xx"].exit_code, 5)
        self.assertEqual(scenarios["transport_failure"].exit_code, 255)


class FaraFixtureTest(unittest.TestCase):
    def test_success_data_point_carries_status_and_answer(self):
        body = loads_json(catalog.fixture_text("fara-agent/data_point_complete.json"))
        self.assertEqual(body["solver_log"]["status"], "complete")
        self.assertTrue(body["solver_log"]["outcome"]["answer"])

    def test_success_stdout_names_the_answer(self):
        self.assertIn("Final Answer:", catalog.fixture_text("fara-agent/stdout_complete.txt"))

    def test_waiting_stdout_asks_the_user(self):
        self.assertIn("Fara asks:", catalog.fixture_text("fara-agent/stdout_waiting.txt"))

    def test_events_contain_action_records(self):
        actions = [line for line in catalog.fixture_text("fara-agent/events.jsonl").splitlines()
                   if '"type": "action"' in line]
        self.assertGreaterEqual(len(actions), 3)
        for line in actions:
            self.assertIn("action", loads_json(line))

    def test_malformed_data_point_is_not_valid_json(self):
        with self.assertRaises(json.JSONDecodeError):
            loads_json(catalog.fixture_text("fara-agent/data_point_malformed.json.txt"))

    def test_markdown_is_a_real_document(self):
        markdown = catalog.fixture_text("fara-agent/page.md")
        self.assertGreater(len(markdown), 200)
        self.assertTrue(markdown.lstrip().startswith("#"))

    def test_fara_failure_stderr_names_the_failure(self):
        self.assertIn("403", catalog.fixture_text("fara-agent/forbidden.txt"))
        self.assertIn("503", catalog.fixture_text("fara-agent/bad_gateway.txt"))
        self.assertIn("command not found", catalog.fixture_text("fara-agent/transport.txt"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
