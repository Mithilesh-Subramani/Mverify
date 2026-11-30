# Mverify 0.17.0 — Mcore Evidence Intelligence

Mverify is a local-first RTL verification workbench. Mcore provides local model integration, project-scoped engineering retrieval and evidence-oriented reasoning.

## Implemented in 0.17.0

- Fixed the architecture-options UI contract: the UI accepts the architecture generator's `components` schema and legacy `agents` data.
- Replaced the duplicate ad-hoc Ollama call in architecture reasoning with the shared Ollama adapter.
- Added an Ollama adapter with `/api/version` and `/api/tags` discovery, `/api/chat` generation, `/api/generate` fallback for older servers, `/api/embed` embeddings and `/api/embeddings` fallback for older servers.
- Added actionable HTTP/network errors, model discovery and optional inference diagnostics.
- Made embedding failure recovery automatic with bounded backoff. A temporary outage no longer disables vector retrieval for the lifetime of the process.
- Added embedding-dimension consistency checks. Re-index a project when changing embedding model/dimension.
- Improved RTL retrieval tokenization for short identifiers and added module-scoped SystemVerilog ingestion with line provenance (`KnowledgeStore.ingest_rtl_text`).
- Added API route `/api/v1/knowledge/ingest_rtl`.
- Added Synopsys URG report import for text, HTML and JSON exports, normalized metrics, raw report hash/provenance and baseline comparison.
- Added API routes `/api/v1/coverage/import`, `/api/v1/coverage/compare`, and `/api/v1/ollama/diagnostics`.
- Added UI panels for URG report import and Ollama diagnostics.
- Added automated tests for coverage parsing, report comparison, Ollama compatibility and embedding recovery.

## Linux / RHEL installation

Python 3.11+ is required. Use Bash:

```bash
python3.11 --version
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,ui]'
python -m pytest -q
streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

For a remote server, use SSH port forwarding from your workstation:

```bash
ssh -L 8501:127.0.0.1:8501 user@your-rhel-host
```

Then open `http://127.0.0.1:8501` on your workstation.

Start the Mcore API in a second terminal:

```bash
source .venv/bin/activate
python -m mcore.api.server
```

Mcore binds to loopback by default. Do not expose it or Ollama directly to the public internet.

## Ollama setup

Install Ollama using your organization's approved process. Confirm it is reachable:

```bash
ollama --version
ollama list
curl -sS http://127.0.0.1:11434/api/tags
```

The default configured models are `qwen2.5-coder:14b` and `nomic-embed-text:latest`. Install models only if suitable for the host:

```bash
ollama pull qwen2.5-coder:14b
ollama pull nomic-embed-text:latest
```

If you use different models, set `MCORE_MODEL` and `MCORE_EMBEDDING_MODEL` in the environment before starting Mcore. Model names must match `ollama list`.

## Synopsys URG coverage workflow

Run VCS with coverage instrumentation appropriate to your design and installed Synopsys release. Example only; validate flags against local VCS help and your team's methodology:

```bash
vcs -full64 -sverilog -ntb_opts uvm-1.2 \
  -cm line+cond+branch+tgl+fsm+assert \
  -f tb/uvm/pcie_gen4_uvm.f -top pcie_gen4_tb_top \
  -o simv_mcore -l compile.log

./simv_mcore +UVM_TESTNAME=pcie_gen4_base_test \
  -cm line+cond+branch+tgl+fsm+assert -l sim.log

urg -dir simv_mcore.vdb -report urgReport -format text
```

Open Mverify and upload a URG `.txt`, `.html` or `.json` report in **Synopsys coverage intelligence**. The parser imports only fields it recognizes. Unsupported formats are retained as unrecognized; it does not invent metrics. URG output differs by Synopsys release and report configuration, so validate the parser against a report exported by your licensed server.

## Important boundaries

- This release parses exported URG reports. It does not inspect proprietary `.vdb` internals or launch VCS/URG automatically.
- Text/HTML/JSON parsers are conservative. The included tests use synthetic fixtures. Live parsing against your actual Synopsys version remains to be validated.
- Code coverage is not functional correctness or protocol compliance.
- SystemVerilog module-scoped RAG ingestion is a structural retrieval aid, not full SystemVerilog elaboration or semantic analysis.
- Ollama must be separately installed and have the configured models. Mverify starts without it and labels vector retrieval degraded when embeddings are unavailable.
- The UI's coverage import stores the uploaded report under the configured Mverify log directory. Keep licensed/proprietary reports on approved local storage.
- Generated UVM remains subject to engineer review and VCS compile/simulation validation.
- No PCIe compliance certification, formal proof or complete autonomous root-cause analysis is claimed.

See `CHANGELOG_v0.17.0.md`, `TEST_RESULTS_v0.17.0.md`, and `KNOWN_LIMITATIONS_v0.17.0.md`.
