# Mverify 0.17.1 — RHEL headless test fix

- Moved Mcore response formatting helpers into `mverify.core.presentation`, which has no Tkinter dependency.
- Updated presentation tests to import the headless module rather than the desktop GUI module.
- Kept the native Tk desktop optional; it still requires the operating-system Tkinter package.
- Updated RHEL setup documentation to recommend the Streamlit workbench and explain the optional Tk dependency.
- Validation in a Python 3.11 environment without Tkinter: `python -m compileall -q app.py desktop_app.py mverify mcore` and `python -m pytest -q` (82 passed).

This does not establish live Ollama, Synopsys VCS/URG, Verdi, or PCIe RTL simulation functionality.
