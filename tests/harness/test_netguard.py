"""The hermeticity guard must bite: external names and addresses are refused, loopback works."""

from __future__ import annotations

import socket
import unittest

from tests.harness import netguard
from tests.harness.origin import Origin


class NetguardTest(unittest.TestCase):
    def test_loopback_identities_are_allowed(self):
        for host in ("127.0.0.1", "localhost", "::1", None):
            self.assertTrue(netguard.is_loopback(host), host)
        for host in ("example.com", "8.8.8.8", "cdn.vendor.example"):
            self.assertFalse(netguard.is_loopback(host), host)

    def test_install_is_idempotent(self):
        netguard.install()
        self.assertTrue(netguard.installed())

    def test_external_name_resolution_is_blocked(self):
        with self.assertRaises(RuntimeError) as caught:
            socket.getaddrinfo("example.com", 80)
        self.assertIn("hermetic", str(caught.exception))
        self.assertIn("example.com", str(caught.exception))

    def test_external_address_connect_is_blocked(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with self.assertRaises(RuntimeError) as caught:
                sock.connect(("8.8.8.8", 53))
        finally:
            sock.close()
        self.assertIn("hermetic", str(caught.exception))

    def test_loopback_connect_is_allowed(self):
        with Origin() as origin:
            sock = socket.create_connection(origin.address, timeout=2.0)
            try:
                self.assertEqual(sock.getpeername()[0], "127.0.0.1")
            finally:
                sock.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
