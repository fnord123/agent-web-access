"""Test equipment: a loopback HTTP origin, vendor-shaped fakes, and hermeticity guard.

Importing this package installs the loopback-only audit hook (netguard). Every harness
self-test therefore runs with outbound network blocked at the socket layer, not by
convention.
"""

from . import netguard

netguard.install()
