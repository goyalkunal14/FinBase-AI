"""Reproducible, reference-based evaluation; metrics are heuristic proxies."""
import json,time,re
from pathlib import Path
from collections import Counter
from .generator import answer
ROOT=Path(__file__).resolve().parents[1]
def evaluate(corpus,strategy="hybrid",use_llm=False):
    cases=json.loads((ROOT/"data"/"evaluation.json").read_text())
    rows=[]
    for case in cases:
        r=answer(corpus,case["question"],k=5,strategy=strategy,use_llm=use_llm)
        expected=case.get("source")
        expected_terms=case.get("contains",[])
        abstain=not expected
        ans=r["answer"].lower()
        correctness=r["abstained"] if abstain else (not r["abstained"] and all(x.lower() in ans for x in expected_terms))
        rank=next((x["rank"] for x in r["retrieved"] if x["filename"]==expected and (not case.get("evidence") or all(t.lower() in x["text"].lower() for t in case["evidence"]))),None)
        source_ok=(r["abstained"] and not r["sources"]) if abstain else any(x["filename"]==expected and all(t.lower() in x["text"].lower() for t in case.get("evidence",[])) for x in r["sources"])
        grounded=(r["abstained"] and not r["sources"]) or (bool(r["sources"]) and all(re.sub(r"\s+"," ",s["quote"]).strip().lower() in re.sub(r"\s+"," ",s["text"]).strip().lower() for s in r["sources"]))
        rows.append({"question":case["question"],"category":case["category"],"expected":case.get("expected","Abstain"),"answer":r["answer"],"correct":bool(correctness),"source_correct":bool(source_ok),"grounded":bool(grounded),"rank":rank,"answerable":not abstain,"latency_ms":r["latency_ms"],"abstained":r["abstained"],"mode":r["mode"]})
    n=len(rows); valid=[r for r in rows if r["answerable"]]; nv=max(1,len(valid)); un=[r for r in rows if not r["answerable"]]
    metrics={"retrieval_hit_at_5":round(sum(r["rank"] is not None for r in valid)/nv,4),"mrr_at_5":round(sum(1/r["rank"] for r in valid if r["rank"])/nv,4),"answer_correctness":round(sum(r["correct"] for r in rows)/n,4),"groundedness":round(sum(r["grounded"] for r in rows)/n,4),"citation_accuracy":round(sum(r["source_correct"] for r in rows)/n,4),"abstention_accuracy":round(sum(r["abstained"] for r in un)/max(1,len(un)),4),"avg_latency_ms":round(sum(r["latency_ms"] for r in rows)/n,1)}
    return {"metrics":metrics,"cases":rows,"total":n,"mode_breakdown":dict(Counter(r["mode"] for r in rows)),"strategy":strategy,"mode":"Configured LLM (with fallback)" if use_llm else "Local extractive","note":"Correctness uses expected substrings, evidence hit uses source plus required terms, groundedness verifies exact quotes. These are automatic proxies, not human semantic judgments."}
