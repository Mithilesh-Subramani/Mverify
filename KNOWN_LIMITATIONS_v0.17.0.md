# Known limitations — Mverify 0.17.0

1. **Synopsys coverage:** Import supports conservative text, HTML and JSON report patterns. Synopsys URG report layouts vary by release/options. Validate against the user's real report. `.vdb` is not parsed directly; use URG exports.
2. **Coverage semantics:** Imported code coverage is not protocol compliance, functional correctness or requirement closure. Functional coverage and assertion reports are retained only when recognizable in supported exports.
3. **Ollama:** Model names are configurable. The service and models must be installed on the host. Health checks establish connectivity/capability, not reasoning quality.
4. **RAG:** RTL ingestion splits by module and keeps approximate line ranges. It is not a full SystemVerilog parser/elaborator. Hybrid relevance needs evaluation against a curated engineering query set.
5. **Embeddings:** A model/dimension change requires re-indexing. Existing vectors are not automatically re-embedded or migrated.
6. **Protocol reasoning:** PCIe requirements must come from user-provided/licensed specifications. Candidate signal naming and architecture are not confirmed interface contracts.
7. **UVM:** Generated environments require review, compile and simulation on the licensed EDA host. No VCS/Verdi binaries or licenses are included.
8. **Waveforms:** Existing CSV handshake analysis is observational. It does not infer full transaction semantics or guarantee root cause.
9. **Cloud:** Cloud inference remains opt-in and requires explicit approval and `approved_for_cloud` classification. Local-only is recommended for confidential RTL/specs/logs.
