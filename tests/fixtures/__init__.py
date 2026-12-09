"""Vendor-shaped wire fixtures and their scenario catalog.

Data files here reproduce the observable wire shape of each external dependency. They are
synthetic but vendor-shaped: field names, nesting, status codes and failure modes match what
the service actually returns. Nothing here assumes an internal adapter signature - that is
Phase B, after interfaces/ lands.
"""

from . import catalog

__all__ = ["catalog"]
