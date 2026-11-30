# Install Mverify 0.17.0 on Linux / RHEL

Use **Bash**, not PowerShell. From the extracted project root:

```bash
python3.11 --version
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,ui]'
python -m pytest -q
```

Launch Streamlit:

```bash
streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Launch Mcore API in another Bash terminal:

```bash
cd /path/to/Mverify_0.17.0
source .venv/bin/activate
python -m mcore.api.server
```

For a remote server, run this on your workstation:

```bash
ssh -L 8501:127.0.0.1:8501 username@rhel-host
```

Open `http://127.0.0.1:8501` locally. Do not expose Mcore/Ollama publicly.

Check Ollama:

```bash
ollama --version
ollama list
curl -i http://127.0.0.1:11434/api/tags
```

See `README_v0.17.0.md` for model setup, URG workflow and limitations.
