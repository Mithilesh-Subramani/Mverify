# Test results — Mverify 0.17.0

Environment: Python 3 in the package build environment. Proprietary Synopsys tools and a live Ollama service were not available for release validation.

Command:

```bash
python3 -m compileall -q app.py mcore mverify
python3 -m pytest -q
```

Result at packaging time: **82 passed** (unit and local integration tests).

Coverage parser tests use synthetic text/JSON URG-like fixtures. They validate normalization, provenance, unsupported-report handling and comparison. They do not establish compatibility with every Synopsys URG release.

Not run:
- Live VCS compile/simulation.
- Live URG export from a `.vdb` database.
- Verdi waveform inspection.
- Live Ollama chat/embed inference on the user's RHEL host.
- End-to-end PCIe protocol compliance regression.
