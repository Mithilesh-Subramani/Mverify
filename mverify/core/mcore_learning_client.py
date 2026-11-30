"""Best-effort client for recording Mverify outcomes in the local Mcore learning API.

Experience capture is non-blocking: an Mcore outage must not prevent RTL analysis
or UVM generation. This records generation events; it does not claim that generated
UVM is functionally correct or update model weights.
"""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def record_mcore_experience(*, task_type, task, prediction, outcome, evidence,
                            project_id=None, notes=""):
    base_url = os.environ.get("MCORE_API_URL", "http://127.0.0.1:8765").rstrip("/")
    payload = {
        "task_type": task_type,
        "task": task,
        "prediction": prediction,
        "outcome": outcome,
        "evidence": evidence,
        "project_id": project_id,
        "notes": notes,
    }
    request = Request(
        base_url + "/learning/experience",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
            return {"recorded": response.status in (200, 201), "response": body}
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        return {"recorded": False, "error": str(exc)}


def _post_mcore(path, payload, timeout=20):
    """POST to the loopback Mcore API; return structured, non-throwing status."""
    base_url = os.environ.get("MCORE_API_URL", "http://127.0.0.1:8765/api/v1").rstrip("/")
    if not base_url.endswith("/api/v1"):
        base_url += "/api/v1"
    request = Request(base_url + path, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            return {"ok": response.status in (200, 201), "status": response.status,
                    "response": json.loads(response.read().decode("utf-8"))}
    except HTTPError as exc:
        try: detail = json.loads(exc.read().decode("utf-8"))
        except Exception: detail = {"error": str(exc)}
        return {"ok": False, "status": exc.code, "error": detail}
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}


def index_rtl_source(*, source, text, project_id, source_sha256=None):
    """Index one RTL source into the local, project-isolated Mcore RAG store."""
    return _post_mcore("/knowledge/ingest_rtl", {"source": str(source), "text": text,
        "project_id": str(project_id), "source_sha256": source_sha256})


def search_mcore_knowledge(*, query, project_id, limit=8):
    """Retrieve project-scoped engineering evidence from Mcore."""
    base_url = os.environ.get("MCORE_API_URL", "http://127.0.0.1:8765/api/v1").rstrip("/")
    if not base_url.endswith("/api/v1"):
        base_url += "/api/v1"
    request = Request(base_url + "/knowledge/search", data=json.dumps({"query": query,
        "project_id": str(project_id), "limit": int(limit)}).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=20) as response:
            return {"ok": response.status == 200, "response": json.loads(response.read().decode("utf-8"))}
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}
