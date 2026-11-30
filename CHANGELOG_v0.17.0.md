# Mverify 0.17.0

## Fixed
- Architecture UI `agents`/`components` schema mismatch.
- Architecture reasoning now uses the shared Ollama client instead of a separate endpoint implementation.

## Added
- Ollama version/model diagnostics and API compatibility fallbacks.
- Recoverable embedding service with bounded retry backoff and vector dimension guard.
- RTL module-scoped ingestion with source line provenance and improved identifier retrieval.
- Synopsys URG text/HTML/JSON report parser, report provenance, normalized coverage metrics and comparison support.
- Coverage import, compare and Ollama diagnostic API endpoints.
- Streamlit panels for coverage report import and Ollama health.
- Automated regression tests for these features.

## Preserved
- Existing UVM generators, PCIe discovery, project-scoped knowledge, design model, verification planner, simulation backend and desktop entry point.

## Not claimed
- No live VCS/URG execution or parsing against the user's proprietary Synopsys installation was possible in this environment.
- No full SystemVerilog elaborator, full spec traceability, complete protocol reference model or automatic protocol-compliance proof is included.
