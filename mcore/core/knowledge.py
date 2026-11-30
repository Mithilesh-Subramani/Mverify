"""Project-scoped hybrid knowledge store with optional Ollama embeddings.

Lexical retrieval always works. Vector retrieval is enabled when an embedding
model is configured and the Ollama /api/embed endpoint is available.
"""
from __future__ import annotations
import sqlite3, hashlib, datetime, re, json, math, time
from pathlib import Path


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z_$][a-zA-Z0-9_$+-]*", (text or "").lower())


def _cosine(a, b):
    if not a or not b or len(a) != len(b): return 0.0
    dot=sum(x*y for x,y in zip(a,b)); na=math.sqrt(sum(x*x for x in a)); nb=math.sqrt(sum(y*y for y in b))
    return dot/(na*nb) if na and nb else 0.0


class KnowledgeStore:
    def __init__(self, path, embedder=None):
        self.path=str(Path(path).expanduser()); self.embedder=embedder
        self._embedding_disabled = False
        self._embedding_disabled_reason = None
        self._embedding_retry_after = 0.0
        self._embedding_failures = 0
        self._embedding_dimension = None
        Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(self.path) as c:
            c.execute("CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY, source TEXT, sha256 TEXT UNIQUE, topic TEXT, content TEXT, created_at TEXT)")
            cols={r[1] for r in c.execute("PRAGMA table_info(chunks)")}
            if "project_id" not in cols: c.execute("ALTER TABLE chunks ADD COLUMN project_id TEXT NOT NULL DEFAULT '__legacy__'")
            if "embedding" not in cols: c.execute("ALTER TABLE chunks ADD COLUMN embedding TEXT")
            for name,decl in (("module","TEXT"),("symbol","TEXT"),("line_start","INTEGER"),("line_end","INTEGER"),("source_sha256","TEXT")):
                if name not in cols: c.execute(f"ALTER TABLE chunks ADD COLUMN {name} {decl}")
            c.execute("CREATE INDEX IF NOT EXISTS idx_chunks_project ON chunks(project_id)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_chunks_project_module ON chunks(project_id,module,symbol)")

    @staticmethod
    def chunk_text(text, max_chars=1800, overlap=180):
        text=(text or "").strip()
        if not text: return []
        paras=re.split(r"\n\s*\n",text); chunks=[]; buf=""
        for para in paras:
            para=para.strip()
            if not para: continue
            if len(para)>max_chars:
                if buf: chunks.append(buf); buf=""
                start=0
                while start<len(para):
                    end=min(len(para),start+max_chars); chunks.append(para[start:end])
                    if end==len(para): break
                    start=end-overlap
            elif len(buf)+len(para)+2<=max_chars: buf=(buf+"\n\n"+para).strip()
            else: chunks.append(buf); buf=para
        if buf: chunks.append(buf)
        return chunks

    def _embedding(self, text):
        if not self.embedder: return None
        # Recover automatically after transient Ollama failures. Do not leave
        # vector retrieval permanently disabled for the lifetime of the process.
        if self._embedding_disabled and time.monotonic() < self._embedding_retry_after:
            return None
        try:
            vector=self.embedder(text)
            if not vector:
                raise RuntimeError("embedding provider returned no vector")
            if self._embedding_dimension is not None and len(vector) != self._embedding_dimension:
                raise RuntimeError(f"embedding dimension changed from {self._embedding_dimension} to {len(vector)}; re-index project with one embedding model")
            self._embedding_dimension = len(vector)
            self._embedding_disabled=False
            self._embedding_disabled_reason=None
            self._embedding_failures=0
            self._embedding_retry_after=0.0
            return vector
        except Exception as exc:
            self._embedding_failures += 1
            self._embedding_disabled=True
            self._embedding_disabled_reason=str(exc)
            self._embedding_retry_after=time.monotonic()+min(300, 5 * (2 ** min(self._embedding_failures-1, 6)))
            return None

    def embedding_status(self):
        retry_in=max(0, round(self._embedding_retry_after-time.monotonic(), 1)) if self._embedding_disabled else 0
        return {"configured":self.embedder is not None,"enabled":bool(self.embedder) and not self._embedding_disabled,
                "disabled":self._embedding_disabled,"mode":"lexical_only" if self._embedding_disabled or not self.embedder else "hybrid",
                "fallback":"lexical" if self._embedding_disabled or not self.embedder else None,
                "reason":self._embedding_disabled_reason,"retry_in_seconds":retry_in,
                "failures":self._embedding_failures,"embedding_dimension":self._embedding_dimension}

    def ingest_text(self, source, text, topic="unclassified", project_id="__legacy__", *,
                    module=None, symbol=None, line_start=None, line_end=None, source_sha256=None):
        chunks=self.chunk_text(text); now=datetime.datetime.now(datetime.timezone.utc).isoformat(); inserted=0
        with sqlite3.connect(self.path) as c:
            for content in chunks:
                digest=hashlib.sha256((str(project_id)+"\0"+str(source)+"\0"+str(topic)+"\0"+str(module)+"\0"+str(symbol)+"\0"+str(line_start)+"\0"+content).encode()).hexdigest()
                emb=self._embedding(content)
                cur=c.execute("INSERT OR IGNORE INTO chunks(source,sha256,topic,content,created_at,project_id,embedding,module,symbol,line_start,line_end,source_sha256) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (str(source),digest,str(topic),content,now,str(project_id),json.dumps(emb) if emb else None,
                     module,symbol,line_start,line_end,source_sha256))
                inserted+=cur.rowcount
        return {"source_sha256":hashlib.sha256((text or "").encode()).hexdigest(),"chunks":len(chunks),"inserted":inserted,"project_id":project_id}

    @staticmethod
    def chunk_systemverilog(text: str, max_chars: int = 2600):
        """Split SV by module boundaries and preserve approximate source lines."""
        lines=(text or "").splitlines()
        chunks=[]; start=0; module="unknown"
        module_re=re.compile(r"^\s*module\s+(?:automatic\s+|static\s+)?([A-Za-z_$][\w$]*)")
        end_re=re.compile(r"^\s*endmodule\b")
        while start < len(lines):
            match=module_re.match(lines[start]);
            if match: module=match.group(1)
            end=start
            while end < len(lines):
                if end > start and module_re.match(lines[end]): break
                if end_re.match(lines[end]):
                    end += 1; break
                end += 1
            if end == start: end += 1
            block="\n".join(lines[start:end]).strip()
            if block:
                # Oversized modules are split into bounded, overlapping windows.
                if len(block) <= max_chars:
                    chunks.append({"content":block,"module":module,"line_start":start+1,"line_end":end})
                else:
                    buf=[]; size=0; part_start=start
                    for offset,line in enumerate(lines[start:end]):
                        if size+len(line)+1 > max_chars and buf:
                            chunks.append({"content":"\n".join(buf),"module":module,"line_start":part_start+1,"line_end":start+offset})
                            part_start=start+offset; buf=[]; size=0
                        buf.append(line); size += len(line)+1
                    if buf: chunks.append({"content":"\n".join(buf),"module":module,"line_start":part_start+1,"line_end":end})
            start=end
        return chunks

    def ingest_rtl_text(self, source, text, project_id, topic="rtl", source_sha256=None):
        """Index RTL as module-scoped chunks with line provenance."""
        records=self.chunk_systemverilog(text)
        inserted=0; now=datetime.datetime.now(datetime.timezone.utc).isoformat()
        with sqlite3.connect(self.path) as c:
            for item in records:
                content=item["content"]
                # Add declarations and identifiers to searchable metadata, not fabricated semantics.
                symbols=list(dict.fromkeys(re.findall(r"\b[A-Za-z_$][A-Za-z0-9_$]*\b",content)))
                digest=hashlib.sha256((str(project_id)+"\0"+str(source)+"\0"+content).encode()).hexdigest()
                emb=self._embedding(content)
                cur=c.execute("INSERT OR IGNORE INTO chunks(source,sha256,topic,content,created_at,project_id,embedding,module,symbol,line_start,line_end,source_sha256) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (str(source),digest,str(topic),content,now,str(project_id),json.dumps(emb) if emb else None,
                     item["module"],None,item["line_start"],item["line_end"],source_sha256))
                inserted += cur.rowcount
        return {"source":str(source),"project_id":project_id,"chunks":len(records),"inserted":inserted,
                "modules":sorted({x["module"] for x in records}),"source_sha256":source_sha256 or hashlib.sha256((text or "").encode()).hexdigest()}

    def clear_project(self, project_id):
        with sqlite3.connect(self.path) as c: cur=c.execute("DELETE FROM chunks WHERE project_id=?",(str(project_id),))
        return {"project_id":project_id,"deleted_chunks":cur.rowcount}

    def project_status(self, project_id):
        with sqlite3.connect(self.path) as c:
            row=c.execute("SELECT COUNT(*),COUNT(DISTINCT source),MAX(created_at) FROM chunks WHERE project_id=?",(str(project_id),)).fetchone()
        return {"project_id":project_id,"chunks":row[0],"sources":row[1],"last_indexed_at":row[2]}

    def search(self, query, limit=8, project_id=None, module=None, symbol=None):
        terms=list(dict.fromkeys(_tokens(query)))
        if not terms: return []
        qemb=self._embedding(query)
        with sqlite3.connect(self.path) as c:
            if project_id is None:
                rows=c.execute("SELECT source,topic,content,created_at,project_id,embedding,module,symbol,line_start,line_end,source_sha256 FROM chunks").fetchall()
            else:
                rows=c.execute("SELECT source,topic,content,created_at,project_id,embedding,module,symbol,line_start,line_end,source_sha256 FROM chunks WHERE project_id=?",(str(project_id),)).fetchall()
        scored=[]
        for source,topic,content,created,pid,rawemb,mod,sym,line_start,line_end,source_sha in rows:
            if module and (not mod or str(mod).lower()!=str(module).lower()): continue
            if symbol and (not sym or str(sym).lower()!=str(symbol).lower()): continue
            low=content.lower(); lex=sum(low.count(t) for t in terms)
            # Exact SV identifier matches are high-value retrieval evidence.
            identifiers=set(re.findall(r"[a-zA-Z_$][a-zA-Z0-9_$]*", query.lower()))
            exact_hits=sum(1 for token in identifiers if re.search(r"(?<![a-zA-Z0-9_$])"+re.escape(token)+r"(?![a-zA-Z0-9_$])", low))
            lex += exact_hits * 2
            vec=0.0
            if qemb and rawemb:
                try: vec=max(0.0,_cosine(qemb,json.loads(rawemb)))
                except Exception: pass
            # Hybrid score: normalized lexical signal plus semantic cosine.
            score=(0.55*(lex/(lex+3.0)) + 0.45*vec) if qemb else (lex/(lex+3.0))
            if lex or vec>=0.18:
                # Module and symbol constraints narrow metadata when it exists;
                # unannotated legacy chunks remain eligible with a modest penalty.
                scored.append((score,lex,vec,source,topic,content,created,pid,mod,sym,line_start,line_end,source_sha))
        scored.sort(key=lambda x:(x[0],x[1],x[6]),reverse=True)
        return [{"source":s,"topic":t,"content":content,"score":round(score,4),"lexical_score":lex,
                 "semantic_score":round(vec,4),"retrieval_method":"hybrid" if vec else "lexical",
                 "created_at":dt,"project_id":pid,"module":mod,"symbol":sym,
                 "line_start":line_start,"line_end":line_end,"source_sha256":source_sha}
                for score,lex,vec,s,t,content,dt,pid,mod,sym,line_start,line_end,source_sha in scored[:max(1,min(int(limit),50))]]
