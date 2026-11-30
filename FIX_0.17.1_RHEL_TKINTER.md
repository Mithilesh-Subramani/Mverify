# Fix for `ModuleNotFoundError: No module named tkinter`

The test suite previously imported `desktop_app.py` only to test response formatting. That module imports Tkinter at import time, which prevented pytest collection on headless RHEL hosts.

The formatter now lives in `mverify/core/presentation.py`. Tests import that headless module. The Streamlit UI and Mcore API do not require Tkinter.

To update, extract this release into a new directory and run:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,ui]"
python -m pytest -q
```

Run the UI:

```bash
streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Only if the native Tk desktop is required, install the RHEL Tkinter package matching the active Python installation (often `python3-tkinter`; verify package availability for the server's Python build). Do not install Tkinter through pip.
