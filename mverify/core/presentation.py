"""Headless formatting helpers for Mcore responses. Safe on servers without Tkinter."""
from __future__ import annotations
import json

def _format_value(value, indent=0):
    """Render structured Mcore output as readable engineering notes."""
    pad="  "*indent
    if isinstance(value, dict):
        lines=[]
        for key,val in value.items():
            label=key.replace("_"," ").strip().capitalize()
            if isinstance(val,(dict,list)):
                lines.append(f"{pad}{label}:")
                lines.append(_format_value(val,indent+1))
            else:
                lines.append(f"{pad}{label}: {val}")
        return "\n".join(x for x in lines if x)
    if isinstance(value,list):
        if not value:return pad+"(none reported)"
        lines=[]
        for item in value:
            if isinstance(item,(dict,list)):
                lines.append(pad+"•")
                lines.append(_format_value(item,indent+1))
            else: lines.append(pad+"• "+str(item))
        return "\n".join(lines)
    return pad+str(value)

def format_mcore_response(data, raw=False):
    if raw:return json.dumps(data,indent=2,ensure_ascii=False)
    if not isinstance(data,dict):return str(data)
    if "results" in data and isinstance(data["results"],list):
        lines=["RAG RETRIEVAL RESULTS", "="*24]
        results=data["results"]
        if not results:lines.append("No matching indexed evidence was found.")
        for i,item in enumerate(results,1):
            lines += [f"\n{i}. {item.get('topic','Evidence')}",f"   Source: {item.get('source','unknown')}",
                      f"   Relevance score: {item.get('score','n/a')}",
                      f"   Retrieval: {item.get('retrieval_method','unknown')} | lexical={item.get('lexical_score','n/a')} | semantic={item.get('semantic_score','n/a')}",
                      f"   Project: {item.get('project_id','unknown')}",
                      "   Evidence:", "   "+str(item.get("content","")).replace("\n","\n   ")]
        return "\n".join(lines)
    result=data.get("result",data)
    if isinstance(result,dict):
        lines=["MCORE ENGINEERING ANALYSIS", "="*28]
        for key in ("design_understanding","confirmed_facts","inferences","assumptions","unknowns","requirement_analysis"):
            if result.get(key) is not None:
                lines += ["\n"+key.replace("_"," ").upper(), _format_value(result.get(key),1)]
        strategy=result.get("verification_strategy")
        if strategy:
            lines += ["\nVERIFICATION STRATEGY",_format_value(strategy,1)]
        for key in ("risks","validation_plan","questions_for_engineer"):
            if result.get(key):lines += ["\n"+key.replace("_"," ").upper(),_format_value(result[key],1)]
        confidence=result.get("confidence")
        if confidence:lines += ["\nCONFIDENCE",_format_value(confidence,1)]
        if data.get("retrieved_sources"):
            lines += ["\nRETRIEVED SOURCES",_format_value(data["retrieved_sources"],1)]
        if data.get("claim_validation"):
            lines += ["\nCLAIM VALIDATION",_format_value(data["claim_validation"],1)]
        if data.get("evidence_context"):
            lines += ["\nEVIDENCE REFERENCES",_format_value(data["evidence_context"],1)]
        lines += ["\nVALIDATION NOTE",str(data.get("validation_status","Review all claims against source RTL and specification."))]
        return "\n".join(lines)
    return _format_value(data)

