"""Section-aware document ingestion and hybrid vector retrieval.
All returned evidence is tied to a real uploaded document and page.
"""
from __future__ import annotations
import hashlib, io, json, math, re, sqlite3, threading, time, os, csv
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from pypdf import PdfReader
from docx import Document

STOP = set(ENGLISH_STOP_WORDS) | {"finbase", "customer", "customers", "please", "tell", "know", "like", "want", "need", "does", "would", "could", "can", "get", "may", "my", "me", "your", "what", "how", "which"}
ALIASES = {
    "repayment": "repay", "repayments": "repay", "charged": "charge", "charges": "charge", "charging": "charge", "fees": "fee",
    "foreclose": "foreclosure", "foreclosed": "foreclosure", "foreclosing": "foreclosure", "closing": "close", "closed": "close",
    "withdrawals": "withdrawal", "withdraw": "withdrawal", "withdrawing": "withdrawal", "deposits": "deposit", "deposited": "deposit",
    "transfers": "transfer", "transactions": "transaction", "payments": "payment", "paying": "pay", "paid": "pay",
    "refunds": "refund", "refunded": "refund", "reversal": "refund", "reversed": "refund", "auto-reversal": "refund",
    "deducted": "debit", "deduction": "debit", "debited": "debit", "deduct": "debit", "deductions": "debit",
    "limits": "limit", "days": "day", "months": "month", "years": "year", "cards": "card", "loans": "loan",
    "citizens": "citizen", "balances": "balance", "required": "require", "requirements": "require", "qualify": "eligibility",
    "verification": "verify", "verified": "verify", "documents": "document", "hours": "hour", "timings": "hour",
    "waived": "waiver", "waive": "waiver", "waiving": "waiver", "prematurely": "premature", "minimum": "min", "maximum": "max",
    "money": "amount", "salary": "income", "salaried": "salary", "interest-free": "grace", "cibil": "credit_score",
    "failed": "fail", "failure": "fail", "fails": "fail", "compensation": "compensate", "compensates": "compensate", "delayed": "delay",
    "working": "business", "daily": "day", "monthly": "month", "yearly": "annual", "insufficient": "insufficient",
    "cost": "fee", "send": "transfer", "sent": "transfer", "representative": "agent", "representatives": "agent", "agents": "agent", "insurance": "insured", "insures": "insured", "rates": "rate", "late": "hour", "atm": "atm", "atms": "atm", "settle": "close",
    "fixed_deposit": "deposit", "cryptocurrency": "crypto", "bitcoin": "crypto", "ethereum": "crypto", "fd": "fixed_deposit", "kyc": "kyc",
}
def clean(s: str) -> str:
    # The supplied PDFs use a square glyph where the rupee symbol should appear.
    return s.replace("\x7f", "•").replace("■", "₹").replace("\u00ad", "").replace("**", "").replace("\r","")
def flat(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()
def tokens(s: str) -> list[str]:
    s=s.lower().replace("fixed deposits","fixed_deposit").replace("fixed deposit","fixed_deposit").replace("credit score","credit_score")
    s=s.replace("auto-reversal","refund")
    for phrase,repl in [("did not go through","failed payment"),("didn't go through","failed payment"),("balance was debited","amount debited"),("balance was deducted","amount debited"),("money back","refund"),("ahead of time","early foreclosure"),("early repayment","foreclosure"),("early closure","foreclosure"),("video verification","video kyc"),("each day","daily limit"),("take out","withdrawal"),("taking out","withdrawal"),("how long","when"),("interest rates","interest rate"),("account details","account information")]:
        s=s.replace(phrase,repl)
    raw=re.findall(r"[a-z_]+|\d+(?:[.,]\d+)*",s)
    return [ALIASES.get(w,w) for w in raw if w not in STOP and len(w)>1 or w.isdigit()]
def numbers(s: str) -> set[str]:
    return {x.replace(",","") for x in re.findall(r"\d+(?:[.,]\d+)*",s)}

@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    filename: str
    title: str
    page: int
    end_page: int
    section: str
    text: str
    question: str = ""
    answer: str = ""
    kind: str = "policy"
    def search_text(self):
        return (self.title + " " + self.section + " " + self.question + " " + self.text) if self.kind=="faq" else (self.title+" "+self.section+" "+self.text)
    def public(self, score=0.0):
        return {**asdict(self),"score":round(float(score),3),"url":f"/api/documents/{self.doc_id}/file#page={self.page}"}

SUPPORTED={".pdf",".docx",".txt",".md",".csv",".json",".jsonl"}
def extract_pages(filename: str, raw: bytes) -> list[str]:
    ext=Path(filename).suffix.lower()
    if ext==".pdf":
        pdf=PdfReader(io.BytesIO(raw))
        if len(pdf.pages)>500: raise ValueError("PDF limit is 500 pages.")
        return [clean(p.extract_text() or "") for p in pdf.pages]
    if ext==".docx":
        doc=Document(io.BytesIO(raw)); lines=[p.text for p in doc.paragraphs]
        for table in doc.tables:
            lines.extend(" | ".join(c.text for c in row.cells) for row in table.rows)
        return [clean("\n".join(lines))]
    s=raw.decode("utf-8-sig")
    if ext in {".json",".jsonl",".csv"}:
        if ext==".csv": rows=list(csv.DictReader(io.StringIO(s)))
        elif ext==".jsonl": rows=[json.loads(line) for line in s.splitlines() if line.strip()]
        else:
            v=json.loads(s); rows=v if isinstance(v,list) else v.get("data",v.get("records",[v])) if isinstance(v,dict) else [v]
        if not isinstance(rows,list): rows=[rows]
        out=[]
        for i,row in enumerate(rows,1):
            if isinstance(row,dict):
                r={str(k).lower():v for k,v in row.items()}; q=r.get("question") or r.get("query"); a=r.get("answer") or r.get("response")
                if q and a: out.append(f"Q{i:03}: {flat(str(q))}\n{flat(str(a))}")
                else: out.append("\n".join(f"{k}: {v}" for k,v in row.items()))
            else: out.append(str(row))
        return [clean(x) for x in out]
    return [clean(s)]

def chunk_document(filename: str, raw: bytes):
    doc_id=hashlib.sha256(raw).hexdigest()[:20]
    pages=extract_pages(filename,raw)
    if not any(p.strip() for p in pages): raise ValueError("No extractable text. OCR scanned PDFs before uploading.")
    title=Path(filename).stem.replace("_"," ").title()
    first=pages[0].split("Document Code:")[0].strip()
    if "Document Code:" in pages[0] and len(first)<180: title=flat(first)
    # Track per-line page location. Ignore the misleading table of contents.
    lines=[]
    for pi,page in enumerate(pages,1):
        for line in page.splitlines():
            s=line.strip()
            if not s or s=="Table of Contents" or re.match(r"^[• ]*\[Section .*\]\(#section-",s): continue
            lines.append((pi,s))
    chunks=[]; seen=set()
    def add(sec,txt,pg,end,question="",answer="",kind="policy"):
        txt=txt.strip()
        if len(txt)<18: return
        key=(kind,flat(question).lower(),re.sub(r"\[Reference.*?\]","",flat(answer or txt)).lower())
        if key in seen: return
        seen.add(key)
        cid=hashlib.sha256(f"{doc_id}|{pg}|{sec}|{txt}".encode()).hexdigest()[:20]
        chunks.append(Chunk(cid,doc_id,filename,title,pg,end,sec,txt,question,answer,kind))
    # FAQ entries can span pages. Keep question and answer together and remove repeated operational boilerplate.
    faq_re=re.compile(r"^Q(\d+)\s*:\s*(.*)",re.I)
    sec_re=re.compile(r"^(Section\s+[\w.-]+\s*:\s*.+|\d+\.\d+\s+[A-Z].+)$",re.I)
    section="Document overview"; section_lines=[]; i=0
    def flush():
        nonlocal section_lines
        if not section_lines: return
        # Split by page, ~220 words with 35 word overlap. Preserve newlines for policy tables.
        batch=[]; size=0
        for pg,line in section_lines:
            wc=len(line.split())
            if batch and (size+wc>250 or pg-batch[0][0]>1):
                add(section,"\n".join(x[1] for x in batch),batch[0][0],batch[-1][0])
                tail=[]; tc=0
                for entry in reversed(batch):
                    if tc+len(entry[1].split())>40: break
                    tail.insert(0,entry); tc+=len(entry[1].split())
                batch=tail; size=tc
            if wc>250:
                words=line.split()
                for pos in range(0,len(words),215): add(section," ".join(words[pos:pos+250]),pg,pg)
            else:
                batch.append((pg,line)); size+=wc
        if batch: add(section,"\n".join(x[1] for x in batch),batch[0][0],batch[-1][0])
        section_lines=[]
    while i<len(lines):
        pg,line=lines[i]; m=faq_re.match(line)
        if m:
            flush(); qid=m[1]; q=m[2]; start=pg; i+=1
            while i<len(lines) and "?" not in q and not faq_re.match(lines[i][1]) and not sec_re.match(lines[i][1]):
                q+=" "+lines[i][1]; i+=1
            q=flat(re.sub(r"\s*\([^()]*?(?:case|query|inquiry)\s*\d+\)\s*$","",q,flags=re.I))
            # Parenthetical case labels can wrap after the question mark.
            if "(" in q and q.count("(")>q.count(")"):
                while i<len(lines) and re.match(r"^(?:(?:case|query|inquiry)\s+)?\d+\)\s*$",lines[i][1],re.I):
                    q+=" "+lines[i][1]; i+=1
                q=re.sub(r"\s*\([^()]*?(?:case|query|inquiry)\s*\d+\)\s*$","",q,flags=re.I)
            q=re.sub(r"\s*\([^()]*?(?:case|query|inquiry)\s*$","",q,flags=re.I)
            body=[]
            while i<len(lines) and not faq_re.match(lines[i][1]) and not sec_re.match(lines[i][1]):
                p,l=lines[i]
                if not l.startswith("•") and (not body or not body[-1][1].startswith("•")): body.append((p,l))
                else: 
                    # Skip FAQ operational metadata until next entry.
                    while i<len(lines) and not faq_re.match(lines[i][1]) and not sec_re.match(lines[i][1]): i+=1
                    break
                i+=1
            raw_answer=flat(" ".join(x[1] for x in body))
            ref=re.search(r"\[Reference\s+(.+?)\]",raw_answer,re.I)
            ans=flat(re.sub(r"\s*\[Reference.*?\]\.?","",raw_answer,flags=re.I))
            sec_match=re.search(r"\bSection\s+(\d+(?:\.\d+)?)",ans,re.I)
            sec=(f"Section {sec_match[1]} · " if sec_match else "")+f"FAQ Q{qid}"
            if ref: sec+=f" · {ref[1]}"
            if ans: add(sec,q+"\n"+ans,start,body[-1][0] if body else start,q,ans,"faq")
            continue
        if sec_re.match(line):
            flush(); section=line; section_lines=[(pg,line)]
        else:
            section_lines.append((pg,line))
        i+=1
    flush()
    if not chunks: raise ValueError("No usable text chunks found.")
    return {"id":doc_id,"filename":filename,"title":title,"pages":len(pages),"chunks":len(chunks),"bytes":len(raw)},chunks

class Corpus:
    def __init__(self, root: Path):
        self.root=root; root.mkdir(parents=True,exist_ok=True); self.files=root/"files"; self.files.mkdir(exist_ok=True)
        self.db=root/"index.sqlite3"; self.lock=threading.RLock()
        with self.connection() as c:
            c.execute("CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, meta TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS chunks (id TEXT PRIMARY KEY, doc_id TEXT NOT NULL, payload TEXT NOT NULL)")
        self.rebuild()
    def connection(self):
        return sqlite3.connect(self.db,timeout=30)
    def list(self):
        with self.connection() as c: return [json.loads(row[0]) for row in c.execute("SELECT meta FROM documents ORDER BY rowid")]
    def add(self, filename, raw, rebuild=True):
        filename=Path(filename).name
        if Path(filename).suffix.lower() not in SUPPORTED: raise ValueError("Unsupported format. Upload PDF, DOCX, TXT, MD, CSV, JSON or JSONL.")
        if len(raw)>15*1024*1024: raise ValueError("Maximum file size is 15 MB.")
        meta,chunks=chunk_document(filename,raw)
        with self.lock:
            if any(d["id"]==meta["id"] for d in self.list()): return {**meta,"duplicate":True}
            dest=self.files/(meta["id"]+Path(filename).suffix.lower()); dest.write_bytes(raw)
            with self.connection() as c:
                c.execute("INSERT INTO documents VALUES (?,?)",(meta["id"],json.dumps(meta)))
                c.executemany("INSERT INTO chunks VALUES (?,?,?)",[(x.id,x.doc_id,json.dumps(asdict(x))) for x in chunks])
            if rebuild: self.rebuild()
        return meta
    def delete(self,doc_id):
        with self.lock:
            docs=[d for d in self.list() if d["id"]==doc_id]
            if not docs: return False
            with self.connection() as c:
                c.execute("DELETE FROM chunks WHERE doc_id=?",(doc_id,)); c.execute("DELETE FROM documents WHERE id=?",(doc_id,))
            for p in self.files.glob(doc_id+".*"): p.unlink(missing_ok=True)
            self.rebuild()
            return True
    def rebuild(self):
        with self.lock:
            with self.connection() as c: chunks=[Chunk(**json.loads(row[0])) for row in c.execute("SELECT payload FROM chunks ORDER BY rowid")]
            self.index=HybridIndex(chunks)
    def file(self,doc_id):
        for d in self.list():
            if d["id"]==doc_id:
                return d,self.files/(doc_id+Path(d["filename"]).suffix.lower())
        return None
    def stats(self):
        docs=self.list()
        return {"documents":len(docs),"pages":sum(x["pages"] for x in docs),"chunks":len(self.index.chunks),"faq_chunks":sum(c.kind=="faq" for c in self.index.chunks),
                "embedding":"SentenceTransformer + TF-IDF" if self.index.semantic is not None else "TF-IDF word + character vectors",
                "retrieval":"Hybrid cosine + BM25 + FAQ reranking", "vector_store":"In-memory sparse vector index; SQLite document persistence"}

class HybridIndex:
    def __init__(self,chunks):
        self.chunks=chunks; self.semantic=None; self.model=None
        if not chunks: return
        texts=[c.search_text() for c in chunks]; self.texts=texts
        self.word=TfidfVectorizer(tokenizer=tokens,token_pattern=None,lowercase=False,ngram_range=(1,2),sublinear_tf=True)
        self.wv=self.word.fit_transform(texts)
        self.char=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),min_df=1,sublinear_tf=True,max_features=45000)
        self.cv=self.char.fit_transform(texts)
        self.qtexts=[c.question if c.question else c.section for c in chunks]
        self.qv=self.word.transform(self.qtexts); self.qcv=self.char.transform(self.qtexts)
        self.termsets=[Counter(tokens(c.section+" "+c.question+" "+c.text)) for c in chunks]
        self.df=Counter(t for count in self.termsets for t in count)
        self.lengths=np.asarray([sum(c.values()) for c in self.termsets]); self.avg=max(1,self.lengths.mean())
        if os.getenv("EMBEDDING_MODEL","").strip():
            try:
                from sentence_transformers import SentenceTransformer
                self.model=SentenceTransformer(os.environ["EMBEDDING_MODEL"])
                self.semantic=self.model.encode(texts,normalize_embeddings=True,show_progress_bar=False)
            except Exception as e:
                print("Semantic embedding unavailable; using TF-IDF:",type(e).__name__,flush=True)
    def retrieve(self, query, k=5, doc_ids=None, strategy="hybrid"):
        if not self.chunks: return []
        qw=self.word.transform([query]); qc=self.char.transform([query])
        w=(self.wv@qw.T).toarray().ravel(); ch=(self.cv@qc.T).toarray().ravel()
        qsim=.65*(self.qv@qw.T).toarray().ravel()+.35*(self.qcv@qc.T).toarray().ravel()
        qt=set(tokens(query)); n=len(self.chunks); bm=np.zeros(n); cov=np.zeros(n)
        idfs={t:math.log(1+(n-self.df.get(t,0)+.5)/(self.df.get(t,0)+.5)) for t in qt}
        denom=max(sum(idfs.values()),.001)
        for i,counter in enumerate(self.termsets):
            for t in qt:
                f=counter.get(t,0)
                if f:
                    bm[i]+=idfs[t]*f*2.5/(f+1.5*(.25+.75*self.lengths[i]/self.avg)); cov[i]+=idfs[t]/denom
        bm=1-np.exp(-bm/8)
        faq=np.array([c.kind=="faq" for c in self.chunks],dtype=float)
        vector=.65*w+.35*ch
        if self.semantic is not None: vector=.5*vector+.5*np.maximum(0,self.semantic@self.model.encode([query],normalize_embeddings=True)[0])
        score=.27*vector+.21*bm+.16*qsim*faq+.36*cov
        if strategy=="vector": score=vector
        elif strategy=="bm25": score=bm
        # Numerals in a query are critical for policy thresholds and qualifiers.
        qnums=numbers(query)
        if qnums:
            for i,c in enumerate(self.chunks):
                if c.kind=="faq" and numbers(c.question) and not qnums.intersection(numbers(c.question)):
                    score[i]*=.77
        allowed=set(doc_ids or [])
        order=np.argsort(-score)
        hits=[]
        for idx in order:
            c=self.chunks[int(idx)]
            if allowed and c.doc_id not in allowed: continue
            if score[idx]<=0: continue
            hits.append((c,float(score[idx]),float(cov[idx]),float(qsim[idx]),float(vector[idx])))
            if len(hits)>=k: break
        return hits
