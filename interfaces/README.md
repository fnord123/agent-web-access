# interfaces

The contract seam between the service and its vendor backends.

`interfaces/protocols.py` holds the four protocols — `SearchBackend`
(SearXNG), `ExtractBackend` (Firecrawl), `RenderBackend` (the local browser),
and `BladebroBackend` (the one-shot container) — plus the `Document` shape
every text/bytes result satisfies. They import nothing from the service, so a
fake that satisfies a protocol is a valid backend.

The production implementations live in `src/web_access/adapters.py`; the one
place a set is chosen is `src/web_access/factory.py`. Callers ask the factory
for the active set instead of naming a vendor, which is what makes a fake
injectable without monkeypatching production modules:

```python
from web_access import factory

factory.set_backends(factory.Backends(
    search=FakeSearch(), extract=FakeExtract(),
    render=FakeRender(), bladebro=FakeBladebro()))
```

`factory.reset_backends()` returns the next call to the production defaults.

The model-facing contract is still the `TOOLS` registry in
`src/web_access/mcp_server.py`: tool names, JSON schemas, and behavioral
descriptions. `docs/OPERATIONS.md` documents the HTTP surface.
