# interfaces

The contract seam between the service and its consumers.

Today the model-facing contract is the `TOOLS` registry in
`src/web_access/mcp_server.py`: tool names, JSON schemas, and behavioral
descriptions. `docs/OPERATIONS.md` documents the HTTP surface.

The adapter protocols for the mocked vendors (`SearchBackend`, `ExtractBackend`,
`RenderBackend`, `BladebroBackend`) and the in-process fakes land here with the
test lab. Until then this directory holds no code: a protocol nobody implements
is not a contract.
