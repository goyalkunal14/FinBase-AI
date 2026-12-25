"""FastAPI service and same-origin web app."""
from __future__ import annotations
import os,time,logging,json
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, File, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .rag import Corpus
from .generator import answer, mode, llm_info, check_llm
from .evaluation import evaluate
from .education import catalog, BY_ID, ARTICLES, loan_catalog
from .auth import AuthStore, RateLimit, Credentials, Signup, COOKIE
from starlette.concurrency import run_in_threadpool
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
# Load a simple .env file without overwriting actual environment variables.
if (ROOT/".env").exists():
    for line in (ROOT/".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key,val=line.split("=",1); os.environ.setdefault(key.strip(),val.strip().strip('"').strip("'"))
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
log=logging.getLogger("finbase.api")
STORE=Path(os.getenv("DATA_DIR",str(ROOT/"storage")))
corpus=None
auth=None
limits=RateLimit()
@asynccontextmanager
async def lifespan(app):
    global corpus,auth,limits
    corpus=Corpus(STORE)
    auth=AuthStore(Path(os.getenv("AUTH_DB_PATH",str(STORE/"accounts.sqlite3"))))
    limits=RateLimit()
    marker=STORE/".seeded"
    if not marker.exists():
        for p in sorted((ROOT/"data").glob("sample_*.pdf")): corpus.add(p.name,p.read_bytes(),rebuild=False)
        corpus.rebuild(); marker.touch()
    log.info("Index ready: %s",corpus.stats())
    yield

app=FastAPI(title="FinBase AI • RAG API",version="1.5.0",description="Evidence-first financial policy support with page-level citations, hybrid retrieval and reproducible evaluation.",lifespan=lifespan)
@app.middleware("http")
async def security(request:Request,call_next):
    start=time.perf_counter()
    path=request.url.path
    # Reject cross-origin browser mutations (cookies also use SameSite=Strict).
    origin=request.headers.get("origin")
    if request.method not in ("GET","HEAD","OPTIONS") and origin and urlsplit(origin).netloc.lower()!=request.headers.get("host","").lower():
        return JSONResponse({"detail":"Cross-origin request rejected."},status_code=403)
    public=path in ("/api/health","/api/auth/signup","/api/auth/signin","/api/auth/logout")
    if path.startswith("/api/") and not public:
        user=await run_in_threadpool(auth.user,request)
        if not user: return JSONResponse({"detail":"Please sign in to continue."},status_code=401,headers={"Cache-Control":"no-store"})
        request.state.user=user
        if request.method=="POST" and path in ("/api/chat","/api/evaluate","/api/llm/check"):
            cap,window={"/api/chat":(18,60),"/api/evaluate":(1,60),"/api/llm/check":(6,60)}[path]
            if not limits.allow((path,user["id"]),cap,window): return JSONResponse({"detail":"Too many requests. Please wait a minute and try again."},status_code=429)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="same-origin"
    response.headers["X-Frame-Options"]="SAMEORIGIN"
    response.headers["X-Response-Time"]=f"{(time.perf_counter()-start)*1000:.1f}ms"
    if request.url.path.startswith("/api/") or path in ("/","/signin","/signup"): response.headers["Cache-Control"]="no-store"
    return response
class History(BaseModel):
    role: str
    content: str=Field(max_length=4000)
class Query(BaseModel):
    question:str=Field(min_length=2,max_length=1200)
    history:list[History]=Field(default_factory=list,max_length=20)
    k:int=Field(5,ge=1,le=12)
    doc_ids:list[str]=Field(default_factory=list,max_length=30)
    strategy:str="hybrid"
    scope:str="auto"
class EvalRequest(BaseModel):
    strategy:str="hybrid"
    use_llm:bool=False
def check_strategy(s):
    if s not in ("hybrid","vector","bm25"): raise HTTPException(400,"Unknown retrieval strategy.")
def login_limit(request,route,email):
    ip=request.client.host if request.client else "unknown"
    if not limits.allow((route,ip),30,600) or not limits.allow((route,email.strip().lower()),8,600):
        raise HTTPException(429,"Too many attempts. Please try again in 10 minutes.")
@app.post("/api/auth/signup",status_code=201)
def signup(data:Signup,request:Request,response:Response):
    login_limit(request,"signup",data.email)
    user=auth.create(data); auth.issue(user,request,response)
    return {"user":user}
@app.post("/api/auth/signin")
def signin(data:Credentials,request:Request,response:Response):
    login_limit(request,"signin",data.email)
    user=auth.verify(data); auth.issue(user,request,response)
    return {"user":user}
@app.get("/api/auth/me")
def account(request:Request): return {"user":request.state.user}
@app.post("/api/auth/logout")
def logout(request:Request,response:Response):
    auth.revoke(request); response.delete_cookie(COOKIE,path="/",samesite="strict")
    return {"ok":True}
@app.get("/api/health")
def health(): return {"status":"ok","mode":mode(),"llm":llm_info(),"education_topics":len(ARTICLES),"uploads_enabled":os.getenv("ALLOW_UPLOADS","true").lower() in ("true","1","yes"),**corpus.stats()}
@app.post("/api/llm/check")
def check_model(): return check_llm()
@app.get("/api/documents")
def documents():
    stats=corpus.stats()
    return {**stats,"document_count":stats["documents"],"documents":corpus.list()}
@app.get("/api/documents/{doc_id}/file")
def file(doc_id:str):
    found=corpus.file(doc_id)
    if not found: raise HTTPException(404,"Document not found.")
    d,p=found
    return FileResponse(p,filename=d["filename"],content_disposition_type="inline")
@app.post("/api/documents")
async def upload(file:UploadFile=File(...)):
    if os.getenv("ALLOW_UPLOADS","true").lower() not in ("true","1","yes"): raise HTTPException(403,"Uploads are disabled.")
    raw=await file.read(15*1024*1024+1)
    try:
        from starlette.concurrency import run_in_threadpool
        return await run_in_threadpool(corpus.add,file.filename or "document.txt",raw)
    except Exception as e:
        log.warning("Document rejected: %s",type(e).__name__)
        raise HTTPException(400,str(e) if isinstance(e,(ValueError,UnicodeDecodeError)) else "Unable to parse this document.")
@app.delete("/api/documents/{doc_id}")
def delete(doc_id:str):
    if os.getenv("ALLOW_UPLOADS","true").lower() not in ("true","1","yes"): raise HTTPException(403,"Document changes are disabled.")
    if not corpus.delete(doc_id): raise HTTPException(404,"Document not found.")
    return {"deleted":True,**corpus.stats()}
@app.get("/api/loans")
def loan_products(): return loan_catalog()
@app.get("/api/education")
def education_catalog(): return catalog()
@app.get("/api/education/{article_id}")
def education_article(article_id:str):
    if article_id not in BY_ID: raise HTTPException(404,"Learning article not found.")
    return BY_ID[article_id].public()
@app.post("/api/chat")
def chat(q:Query):
    check_strategy(q.strategy)
    if q.scope not in ("auto","policy","education"): raise HTTPException(400,"Unknown answer scope.")
    if not q.question.strip(): raise HTTPException(400,"Please enter a question.")
    if q.doc_ids and not set(q.doc_ids).issubset({d["id"] for d in corpus.list()}): raise HTTPException(400,"Invalid document filter.")
    r=answer(corpus,q.question,[x.model_dump() for x in q.history],q.k,q.doc_ids,q.strategy,scope=q.scope)
    log.info("query latency_ms=%s abstained=%s citations=%s mode=%s",r["latency_ms"],r["abstained"],len(r["sources"]),r["mode"])
    return r
@app.post("/api/evaluate")
def eval_api(q:EvalRequest):
    check_strategy(q.strategy)
    if q.use_llm and not llm_info()["configured"]: raise HTTPException(400,"Configure an LLM before running the LLM benchmark.")
    return evaluate(corpus,q.strategy,q.use_llm)
@app.get("/api/evaluation/cases")
def eval_cases(): return json.loads((ROOT/"data"/"evaluation.json").read_text())
@app.get("/signin",include_in_schema=False)
@app.get("/signup",include_in_schema=False)
def auth_page(request:Request):
    if auth.user(request): return RedirectResponse("/",status_code=303)
    return FileResponse(ROOT/"static"/"auth.html")
@app.get("/")
def index(request:Request):
    if not auth.user(request): return RedirectResponse("/signin",status_code=303)
    return FileResponse(ROOT/"static"/"index.html")
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")
