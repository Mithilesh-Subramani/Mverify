import json
from mcore.core.ollama import OllamaClient
from mcore.core.knowledge import KnowledgeStore


def test_ollama_current_api_and_legacy_embedding_fallback(monkeypatch):
    client = OllamaClient(model="coder", embedding_model="embed")
    calls=[]
    def post(path, payload):
        calls.append(path)
        if path == "/api/chat": return {"message":{"content":"{\"ok\":true}"}}
        if path == "/api/embed":
            from mcore.core.ollama import OllamaError
            raise OllamaError(path, "not found", 404)
        if path == "/api/embeddings": return {"embedding":[0.1,0.2]}
        raise AssertionError(path)
    monkeypatch.setattr(client, "model_status", lambda: {"model_available":True,"available_models":["coder"]})
    monkeypatch.setattr(client, "_post", post)
    assert client.generate_json("hello")["ok"] is True
    assert client.embed("hello") == [0.1,0.2]
    assert "/api/embeddings" in calls


def test_knowledge_embedding_recovers_after_failure(tmp_path, monkeypatch):
    state={"fail":True}
    def embed(_):
        if state["fail"]: raise RuntimeError("offline")
        return [1.0,0.0]
    store=KnowledgeStore(tmp_path/"k.sqlite",embedder=embed)
    store._embedding_retry_after=0
    store.ingest_text("a.sv","module alpha;","rtl","p")
    assert store.embedding_status()["mode"] == "lexical_only"
    state["fail"]=False
    store._embedding_retry_after=0
    store.ingest_text("b.sv","module beta;","rtl","p")
    assert store.embedding_status()["mode"] == "hybrid"


def test_model_status_tolerates_old_server_without_version_endpoint(monkeypatch):
    from mcore.core.ollama import OllamaError
    client = OllamaClient(model="coder", embedding_model="embed")
    def version(): raise OllamaError("/api/version", "not found", 404)
    monkeypatch.setattr(client, "version", version)
    monkeypatch.setattr(client, "list_models", lambda: {"models":[{"name":"coder:latest"},{"name":"embed:latest"}]})
    status = client.model_status()
    assert status["connection"] == "connected"
    assert status["model_available"] is True
    assert status["embedding_model_available"] is True
    assert status["version_warning"]
