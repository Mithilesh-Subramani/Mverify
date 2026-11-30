"""Version-tolerant Ollama adapter with explicit capability diagnostics."""
from __future__ import annotations
import json, urllib.request, urllib.error
from typing import Any
from mcore.config import load_config

class OllamaError(RuntimeError):
    def __init__(self, operation: str, message: str, status_code: int | None = None):
        self.operation, self.status_code = operation, status_code
        super().__init__(f"Ollama {operation} failed" + (f" (HTTP {status_code})" if status_code else "") + f": {message}")

class OllamaClient:
    def __init__(self, base_url=None, model=None, timeout=None, embedding_model=None):
        config=load_config()
        self.base_url=(base_url or config.ollama_url).rstrip("/")
        self.model=model or config.model
        self.timeout=timeout or config.request_timeout
        self.embedding_model=embedding_model or config.embedding_model
        self._last_embedding_dimension = None

    def _request(self, method: str, path: str, payload: dict | None = None, timeout=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req=urllib.request.Request(self.base_url+path, data=data,
            headers={"Content-Type":"application/json"} if data is not None else {}, method=method)
        try:
            with urllib.request.urlopen(req,timeout=timeout or self.timeout) as r:
                raw=r.read().decode("utf-8", errors="replace")
            try: return json.loads(raw)
            except json.JSONDecodeError as exc: raise OllamaError(path, "server returned malformed JSON") from exc
        except urllib.error.HTTPError as exc:
            detail=exc.read().decode("utf-8", errors="replace")[:1200]
            raise OllamaError(path, detail or exc.reason, exc.code) from exc
        except urllib.error.URLError as exc:
            raise OllamaError(path, str(getattr(exc,"reason",exc))) from exc
        except TimeoutError as exc:
            raise OllamaError(path, "request timed out") from exc

    def _post(self,path,payload): return self._request("POST",path,payload)
    def version(self): return self._request("GET","/api/version",timeout=min(self.timeout,8))
    def list_models(self): return self._request("GET","/api/tags",timeout=min(self.timeout,12))
    @staticmethod
    def _names(payload):
        return [x.get("name") or x.get("model") for x in payload.get("models",[]) if isinstance(x,dict) and (x.get("name") or x.get("model"))]
    @staticmethod
    def _matches(configured, names):
        return configured in names or (":" not in configured and any(n.split(":",1)[0] == configured for n in names))

    def model_status(self):
        result={"ollama_url":self.base_url,"configured_model":self.model,"embedding_model":self.embedding_model,
                "connection":"failed","chat_endpoint":"not_tested","embedding_endpoint":"not_tested",
                "model_available":False,"embedding_model_available":False,"available_models":[],"version":None,
                "embedding_dimension":self._last_embedding_dimension,"fallback_selected":False}
        try:
            try: result["version"]=self.version().get("version")
            except OllamaError as version_exc:
                # Older Ollama builds may not expose /api/version; /api/tags is
                # the connectivity authority and remains a valid capability.
                result["version_warning"]=str(version_exc)
            payload=self.list_models(); names=self._names(payload)
            result.update(connection="connected",available_models=names,
                model_available=self._matches(self.model,names),
                embedding_model_available=self._matches(self.embedding_model,names))
        except Exception as exc: result["error"]=str(exc)
        return result

    def embed(self,text):
        if not self.embedding_model: return None
        try:
            data=self._post("/api/embed",{"model":self.embedding_model,"input":text})
            vectors=data.get("embeddings") or []
            vector=vectors[0] if vectors else None
        except OllamaError as exc:
            # Older Ollama releases expose /api/embeddings with a singular prompt.
            if exc.status_code != 404: raise
            data=self._post("/api/embeddings",{"model":self.embedding_model,"prompt":text})
            vector=data.get("embedding")
        if not isinstance(vector,list) or not vector: raise OllamaError("embedding","response contained no vector")
        if self._last_embedding_dimension is not None and len(vector)!=self._last_embedding_dimension:
            raise OllamaError("embedding",f"dimension changed from {self._last_embedding_dimension} to {len(vector)}; re-index required")
        self._last_embedding_dimension=len(vector)
        return vector

    def generate_json(self,prompt: str) -> dict[str, Any]:
        status=self.model_status()
        if not status["model_available"]:
            raise RuntimeError("Configured Mcore model is not installed: %s. Available models: %s" % (self.model, ", ".join(status["available_models"]) or "none"))
        try:
            data=self._post("/api/chat",{"model":self.model,"messages":[{"role":"user","content":prompt}],"stream":False,"format":"json"})
            content=(data.get("message") or {}).get("content","")
        except OllamaError as exc:
            if exc.status_code != 404: raise
            data=self._post("/api/generate",{"model":self.model,"prompt":prompt,"stream":False,"format":"json"})
            content=data.get("response","")
        try: parsed=json.loads(content or "{}")
        except json.JSONDecodeError as exc: raise OllamaError("generation","model did not return valid JSON") from exc
        if not isinstance(parsed,dict): raise OllamaError("generation","model response must be a JSON object")
        return parsed

    def diagnostics(self, test_inference=False):
        status=self.model_status()
        if status["connection"]!="connected": return status
        status["chat_endpoint"]="model_available" if status["model_available"] else "model_missing"
        status["embedding_endpoint"]="model_available" if status["embedding_model_available"] else "model_missing"
        if test_inference and status["model_available"]:
            try: self.generate_json('Return JSON only: {"status":"ready"}') ; status["chat_endpoint"]="pass"
            except Exception as exc: status["chat_endpoint"]="fail"; status["chat_error"]=str(exc)
        if test_inference and status["embedding_model_available"]:
            try: self.embed("Mcore embedding health check"); status["embedding_endpoint"]="pass"; status["embedding_dimension"]=self._last_embedding_dimension
            except Exception as exc: status["embedding_endpoint"]="fail"; status["embedding_error"]=str(exc)
        return status
