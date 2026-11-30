"""Import and normalize Synopsys URG coverage exports.

This module parses exported reports; it does not inspect proprietary .vdb internals.
Unknown report structures are retained as warnings, never converted into invented metrics.
"""
from __future__ import annotations
from pathlib import Path
import csv, json, re, hashlib, datetime
from html.parser import HTMLParser

METRICS = ("line", "branch", "condition", "toggle", "fsm", "assertion", "functional")

class _TableParser(HTMLParser):
    def __init__(self): super().__init__(); self.tables=[]; self.table=None; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="table": self.table=[]
        elif tag=="tr" and self.table is not None: self.row=[]
        elif tag in ("td","th") and self.row is not None: self.cell=[]
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split())); self.cell=None
        elif tag=="tr" and self.row is not None:
            if self.table is not None and self.row: self.table.append(self.row)
            self.row=None
        elif tag=="table" and self.table is not None:
            self.tables.append(self.table); self.table=None

def _metric_name(value):
    x=value.lower().replace("coverage","").strip()
    aliases={"statement":"line","lines":"line","block":"line","branches":"branch","conditions":"condition","expression":"condition","expressions":"condition","toggles":"toggle","fsm state":"fsm","state":"fsm","assert":"assertion","assertions":"assertion","covergroup":"functional","functional coverage":"functional"}
    return aliases.get(x,x)

def _pct(value):
    m=re.search(r"(-?\d+(?:\.\d+)?)\s*%",str(value))
    if m: return float(m.group(1))
    return None

def _counts(text):
    # Typical URG table cells include covered / total and optionally percentage.
    m=re.search(r"(\d+)\s*/\s*(\d+)",str(text))
    if not m: return None,None
    return int(m.group(1)),int(m.group(2))

def parse_urg_report(path: str | Path) -> dict:
    p=Path(path); raw=p.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
    text=raw.decode("utf-8",errors="replace")
    result={"source":str(p.resolve()),"sha256":digest,"imported_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "format":p.suffix.lower().lstrip("."),"metrics":{},"objects":[],"warnings":[],"raw_excerpt":text[:2000]}
    if p.suffix.lower()==".json":
        try: data=json.loads(text)
        except json.JSONDecodeError as exc: raise ValueError(f"Invalid JSON coverage export: {exc}")
        result["raw_json"]=data
        _walk_json(data,result)
    elif p.suffix.lower() in (".html",".htm"):
        parser=_TableParser(); parser.feed(text)
        for table in parser.tables:
            for row in table:
                joined=" | ".join(row)
                metric=next((m for m in METRICS if m in _metric_name(joined)),None)
                pct=_pct(joined)
                covered,total=_counts(joined)
                if metric and (pct is not None or total is not None):
                    result["metrics"][metric]={"percent":pct if pct is not None else (100*covered/total if total else None),"covered":covered,"total":total,"source_row":row}
                elif total is not None:
                    result["objects"].append({"name":row[0] if row else "unknown","covered":covered,"total":total,"source_row":row})
    else:
        _parse_text(text,result)
    if not result["metrics"] and not result["objects"]:
        result["warnings"].append("No recognized coverage metrics or objects found. Preserve report and check URG export format/version.")
    result["parse_status"]="parsed" if result["metrics"] or result["objects"] else "unsupported_or_unrecognized"
    result["coverage_is_protocol_compliance"] = False
    return result

def _walk_json(data,result):
    if isinstance(data,dict):
        for key,value in data.items():
            metric=_metric_name(key)
            if metric in METRICS:
                if isinstance(value,dict):
                    pct=value.get("percent",value.get("coverage",value.get("percentage")))
                    cov=value.get("covered"); total=value.get("total")
                    if isinstance(pct,(int,float)) or (cov is not None and total is not None):
                        result["metrics"][metric]={"percent":float(pct) if pct is not None else (100*cov/total if total else None),"covered":cov,"total":total,"raw":value}
                elif isinstance(value,(int,float)): result["metrics"][metric]={"percent":float(value),"covered":None,"total":None,"raw":value}
            if key.lower() in ("uncovered","uncovered_objects","missed_objects") and isinstance(value,list):
                for obj in value: result["objects"].append({"status":"uncovered","raw":obj})
            _walk_json(value,result)
    elif isinstance(data,list):
        for item in data: _walk_json(item,result)

def _parse_text(text,result):
    # URG text exports vary by release. Parse explicit metric labels and preserve
    # unknown lines. Also collect explicitly named uncovered/missed objects.
    for line in text.splitlines():
        low=line.lower(); pct=_pct(line); covered,total=_counts(line)
        metric=None
        for m in METRICS:
            aliases={"line":("line","statement"),"branch":("branch",),"condition":("condition","expression"),"toggle":("toggle",),"fsm":("fsm",),"assertion":("assert",),"functional":("functional","covergroup")}
            if any(a in low for a in aliases[m]): metric=m; break
        if metric and (pct is not None or total is not None):
            result["metrics"][metric]={"percent":pct if pct is not None else (100*covered/total if total else None),"covered":covered,"total":total,"source_line":line.strip()}
        if re.search(r"\b(uncovered|not covered|missed)\b",low):
            result["objects"].append({"status":"uncovered","source_line":line.strip()})

def compare_coverage(baseline: dict, current: dict) -> dict:
    changes={}
    for name in sorted(set(baseline.get("metrics",{}))|set(current.get("metrics",{}))):
        a=baseline.get("metrics",{}).get(name,{}).get("percent"); b=current.get("metrics",{}).get(name,{}).get("percent")
        changes[name]={"baseline_percent":a,"current_percent":b,"delta_percentage_points":round(b-a,3) if isinstance(a,(int,float)) and isinstance(b,(int,float)) else None}
    return {"metrics":changes,"new_uncovered_objects":current.get("objects",[]),"note":"Coverage deltas are report-derived and do not establish protocol compliance."}
