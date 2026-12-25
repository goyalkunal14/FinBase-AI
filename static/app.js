"use strict";
const $=id=>document.getElementById(id);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeStore=(key,fallback)=>{try{return JSON.parse(localStorage.getItem(key))??fallback}catch{return fallback}};
const save=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value))}catch{}};
let user=null, historyKey=null, sessions=[], current=null, stats={}, docs=[], learning=[], learningCategory="All", selectedArticle=null, scope=safeStore("finbase-answer-scope","auto"), filter=[], strategy=safeStore("finbase-strategy","hybrid"), k=safeStore("finbase-k",5), working=false, lastEval=null, evidence=null, view="chat", confirmAction=null;
if(safeStore("finbase-theme","dark")==="light")document.body.classList.add("light");
const api=async(path,options={})=>{let r=await fetch(path,options);if(!r.ok){if(r.status===401){location.replace("/signin");throw new Error("Your session expired. Please sign in again.")}let detail;try{detail=(await r.json()).detail}catch{};throw new Error(typeof detail==="string"?detail:`Request failed (${r.status})`)}return r.json()};
const post=(path,data)=>api(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
function toast(message,error=false){let x=document.createElement("div");x.className="toast"+(error?" error":"");x.textContent=message;$("toasts").append(x);setTimeout(()=>x.remove(),5000)}
function formatBytes(n){return n>=1048576?`${(n/1048576).toFixed(1)} MB`:`${Math.round(n/1024)} KB`}
function shortTitle(c){return c.title.replace(/^FinBase /,"").replace(/ Master (Policy|Guidelines|Document).*/,"").replace(/ Comprehensive Handbook.*/,"").replace(/ & Operational Manual.*/,"").replace(/ & Refund Settlement SOP/," & UPI")}
function persist(){if(historyKey)save(historyKey,sessions);renderHistory()}
function initials(){return (user?.name||"You").split(/\s+/).slice(0,2).map(x=>x[0]?.toUpperCase()).join("")}
function renderHistory(){
 $("historyList").innerHTML=sessions.length?sessions.map(s=>`<button class="history-item ${s.id===current?"active":""}" data-session="${esc(s.id)}"><span>◷</span><span>${esc(s.title)}</span></button>`).join(""):'<div class="history-empty">No conversations yet</div>';
 document.querySelectorAll("[data-session]").forEach(b=>b.onclick=()=>{if(working)return toast("Wait for the current response.");current=b.dataset.session;showView("chat");renderChat();renderHistory()});
}
function session(){return sessions.find(s=>s.id===current)}
function newChat(){if(working)return toast("Wait for the current response.");current=null;filter=[];showView("chat");renderFilter();renderChat();renderHistory();$("question").focus()}
function showView(v){
 view=v;document.querySelectorAll(".view").forEach(x=>x.classList.toggle("hidden",x.id!==`view-${v}`));document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x.dataset.view===v));
 $("pageName").textContent=({chat:"Assistant",knowledge:"Knowledge base",education:"Banking guide",loans:"Loan center",evaluation:"Evaluation",architecture:"RAG architecture"})[v];
 document.body.classList.toggle("no-inspector",v!=="chat");
 $("sidebar").classList.remove("open");
 if(v==="knowledge")renderDocs();
 if(v==="education")loadLearning();
 if(v==="loans")loadLoans();
 if(v==="architecture")renderRuntime();
}
async function refresh(){
 try{
  let d=await api("/api/documents"), h=await api("/api/health");docs=d.documents;stats={...d,...h};
  $("statusLabel").textContent="Knowledge base online";$("indexLabel").textContent=`${d.chunks} chunks indexed`; $("engineName").textContent=h.mode;$("settingsEngine").textContent=h.mode;$("llmSetupHint").textContent=h.llm?.configured?"The model is configured. Test the connection before running the LLM evaluation. Policy and education responses use separate sources.":"No LLM configured. On Render, set LLM_API_KEY, LLM_BASE_URL and LLM_MODEL in Environment and redeploy. Locally, use Ollama or configure .env. Local extraction is a fallback, not the assignment’s full LLM mode.";
  $("heroDocs").textContent=d.documents.length;$("heroPages").textContent=d.pages;$("heroTopics").textContent=h.education_topics??100;$("navLearningCount").textContent=h.education_topics??100;$("navDocCount").textContent=d.documents.length;
  filter=filter.filter(id=>docs.some(d=>d.id===id));$("uploadButton").disabled=!h.uploads_enabled;$("browseButton").disabled=!h.uploads_enabled;$("dropzone").classList.toggle("hidden",!h.uploads_enabled);renderFilter();renderDocs();renderRuntime();
 }catch(e){$("statusLabel").textContent="Service unavailable";$("indexLabel").textContent="Check backend connection";$("engineName").textContent="Offline";toast(e.message,true)}
}
function renderRuntime(){
 if(!stats.status)return;
 $("runtimeDetails").innerHTML=Object.entries({"Embedding model":stats.embedding,"Vector storage":stats.vector_store,"Retriever":stats.retrieval,"Answer engine":stats.mode,"Indexed content":`${docs.length} documents, ${stats.pages} pages, ${stats.chunks} chunks`,"API framework":"FastAPI · Python"}).map(([a,b])=>`<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join("");
}
function renderFilter(){
 $("answerScope").value=filter.length?"policy":scope;$("docFilter").disabled=scope==="education" && !filter.length;
 $("docFilter").textContent=filter.length?`▤ ${filter.length} selected`:"▤ All documents";
 $("filterChip").classList.toggle("hidden",!filter.length);
 $("filterChip").textContent=filter.length?`Policy only · ${filter.length} selected document(s)`:"";
 document.querySelector(".retrieval-mode").textContent="◈ "+({hybrid:"Hybrid search",vector:"Vector search",bm25:"BM25 search"})[strategy];
}
function renderAnswer(text){return esc(text).replace(/^(\b[A-Z][A-Z &/]{4,}\b)$/gm,'<strong class="answer-section">$1</strong>').replace(/\[(\d+)\]/g,(_,n)=>`<button class="inline-cite" data-cite="${n}" title="View citation ${n}">${n}</button>`)}
function renderChat(){
 const s=session();let msgs=s?.messages||[];
 $("welcome").classList.toggle("hidden",msgs.length>0);
 $("messages").innerHTML=msgs.map((m,i)=>{
  if(m.role==="user")return `<div class="message user-message"><div class="bubble">${esc(m.content)}</div><div class="avatar">${esc(initials())}</div></div>`;
  const r=m.result;if(!r)return `<div class="message"><div class="bot-avatar">✳</div><div class="assistant-body"><div class="assistant-header"><b>FinBase AI</b><span class="badge warn">Error</span></div><div class="answer-body">${esc(m.content)}</div></div></div>`;
  return `<div class="message" data-msg="${i}"><div class="bot-avatar">✳</div><div class="assistant-body"><div class="assistant-header"><b>FinBase AI</b><span class="badge ${r.abstained?"warn":r.answer_type==="education"?"education-badge":""}">${r.abstained?"Not found":r.answer_type==="education"?"Banking education":"FinBase policy"}</span></div><div class="answer-body">${renderAnswer(r.answer)}</div>${r.generation_note?`<div class="notice generation-notice" style="margin-top:10px"><p>${esc(r.generation_note)}</p></div>`:""}${r.sources.length?`<div class="source-strip">${r.sources.map(a=>`<button class="source-chip" data-cite="${a.number}"><b>[${a.number}]</b> ${esc(shortTitle(a))}${a.kind==="education"?" · Guide":" · p."+a.page}</button>`).join("")}</div>`:""}<div class="message-footer"><span>${esc(r.mode)} · ${r.latency_ms} ms</span><button data-evidence="${i}">◈ Evidence</button><button data-copy="${i}">▢ Copy</button><button data-feedback="${i}" data-vote="up" aria-label="Mark helpful">${m.feedback==="up"?"✓ Helpful":"♡ Helpful"}</button><button data-feedback="${i}" data-vote="down" aria-label="Mark not helpful">${m.feedback==="down"?"✓ Not helpful":"Not helpful"}</button></div></div></div>`;
 }).join("");
 document.querySelectorAll("[data-cite]").forEach(b=>b.onclick=()=>{let i=Number(b.closest("[data-msg]").dataset.msg);showEvidence(msgs[i].result,Number(b.dataset.cite))});
 document.querySelectorAll("[data-evidence]").forEach(b=>b.onclick=()=>showEvidence(msgs[Number(b.dataset.evidence)].result));
 document.querySelectorAll("[data-copy]").forEach(b=>b.onclick=async()=>{try{await navigator.clipboard.writeText(msgs[Number(b.dataset.copy)].content);toast("Answer copied.")}catch{toast("Clipboard unavailable.",true)}});
 document.querySelectorAll("[data-feedback]").forEach(b=>b.onclick=()=>{msgs[Number(b.dataset.feedback)].feedback=b.dataset.vote;persist();renderChat();toast("Feedback saved locally.")});
 if(working){$("messages").insertAdjacentHTML("beforeend",'<div class="message" id="pending"><div class="bot-avatar">✳</div><div class="assistant-body"><div class="assistant-header"><b>FinBase AI</b><span class="badge">Retrieving evidence</span></div><div class="loading"><i></i><i></i><i></i></div></div></div>')}
 let last=[...msgs].reverse().find(m=>m.result);
 if(last)showEvidence(last.result,0,false);else resetEvidence();
 requestAnimationFrame(()=>$("chatScroll").scrollTop=$("chatScroll").scrollHeight);
}
function resetEvidence(){evidence=null;$("inspectorContent").innerHTML='<div class="inspector-empty"><span>◈</span><h3>Sources appear here</h3><p>Ask a question to see retrieved context, citation links and relevance scores.</p></div>'}
function showEvidence(r,cite=0,open=true){
 if(!r)return;evidence=r;
 if(open){document.body.classList.remove("inspector-closed");document.body.classList.add("show-inspector")}
 const score=Math.round(Math.min(1,r.relevance)*100);
 $("inspectorContent").innerHTML=`<div class="evidence-summary"><div class="section-caption" style="margin-top:0">RETRIEVAL SUMMARY</div><div class="row"><span>Relevance score¹</span><strong>${score}%</strong></div><div class="bar"><div style="width:${score}%"></div></div><div class="row"><span>Retrieved</span><strong>${r.retrieved.length} chunks</strong></div><div class="row"><span>Cited sources</span><strong>${r.sources.length}</strong></div><div class="row"><span>Search latency</span><strong>${r.retrieval_ms} ms</strong></div><div class="row"><span>Engine</span><strong>${esc(r.mode)}</strong></div><small style="color:var(--muted);font-size:9px">¹ Ranking signal, not a calibrated probability.</small></div>
 <div class="section-caption">CITED SOURCES · ${r.sources.length}</div>${r.sources.length?r.sources.map(s=>`<article class="evidence-card ${cite===s.number?"highlight":""}" id="source-${s.number}"><span class="source-number">SOURCE ${s.number}</span><h4>${esc(s.title)}</h4><small>${esc(s.section)}${s.kind==="education"?" · Original learning note":" · Page "+s.page+(s.end_page!==s.page?"–"+s.end_page:"")}</small><blockquote>${esc(s.quote)}</blockquote><a href="${esc(s.url)}" target="_blank" rel="noopener">${s.kind==="education"?esc(s.reference_title||"Read official reference"):"Open original document"} ↗</a></article>`).join(""):'<p style="font-size:12px;color:var(--muted)">No source was cited. The assistant abstained rather than inventing an answer.</p>'}
 <div class="section-caption">RETRIEVED CONTEXT</div>${r.retrieved.map(s=>`<article class="evidence-card"><div class="source-number">#${s.rank} · ${Math.round(s.score*100)}% score</div><h4>${esc(shortTitle(s))}</h4><small>${s.kind==="education"?"Learning article":"Page "+s.page} · ${esc(s.section)}</small><details class="retrieved-details"><summary>${s.kind==="education"?"View learning note":"View chunk"}</summary><pre>${esc(s.text)}</pre></details><a href="${esc(s.url)}" target="_blank" rel="noopener">${s.kind==="education"?"Official reference":"View source"} ↗</a></article>`).join("")}
 ${r.query?'<div class="section-caption">SEARCH QUERY</div><div class="evidence-card" style="font-size:11px;line-height:1.6">'+esc(r.query)+'</div>':""}`;
 if(cite)document.getElementById("source-"+cite)?.scrollIntoView({behavior:"smooth",block:"start"});
}
async function ask(question){
 question=question.trim();if(!question||working||!user)return;
 if(question.length>1200){toast("Limit: 1200 characters.",true);return}
 if(!current){current=crypto.randomUUID?crypto.randomUUID():String(Date.now());sessions.unshift({id:current,title:question.slice(0,65),messages:[]})}
 const s=session(),history=s.messages.map(m=>({role:m.role,content:m.content.slice(0,4000)})).slice(-12);
 s.messages.push({role:"user",content:question});working=true;$("question").value="";$("question").style.height="auto";$("sendButton").disabled=true;persist();showView("chat");renderChat();
 try{const r=await post("/api/chat",{question,history,k,doc_ids:filter,strategy,scope:filter.length?"policy":scope});s.messages.push({role:"assistant",content:r.answer,result:r})}
 catch(e){s.messages.push({role:"assistant",content:"Unable to retrieve an answer: "+e.message+". Try again."});toast(e.message,true)}
 finally{working=false;$("sendButton").disabled=false;persist();renderChat();$("question").focus()}
}
function metric(label,value,sub=""){return `<div class="metric"><label>${esc(label)}</label><strong>${esc(value)}</strong><small>${esc(sub)}</small></div>`}
function renderDocs(){
 const q=$("docSearch").value.toLowerCase();
 $("knowledgeMetrics").innerHTML=metric("Documents",docs.length,"Uploaded policy files")+metric("Indexed pages",stats.pages??"—","Page-level provenance")+metric("Searchable chunks",stats.chunks??"—",`${stats.faq_chunks??0} unique FAQ entries`);
 $("docList").innerHTML=docs.filter(d=>(d.title+" "+d.filename).toLowerCase().includes(q)).map(d=>`<div class="doc-item"><div class="doc-icon">${esc(d.filename.split(".").pop().toUpperCase())}</div><div class="doc-body"><b>${esc(d.title)}</b><small>${esc(d.filename)} · ${d.pages} pages · ${d.chunks} chunks · ${formatBytes(d.bytes)}</small></div><div class="doc-actions"><span class="badge">Indexed</span><a href="/api/documents/${esc(d.id)}/file" target="_blank" rel="noopener">Open ↗</a><button data-ask-doc="${esc(d.id)}">Ask</button><button data-delete="${esc(d.id)}" title="Delete document" ${stats.uploads_enabled===false?"disabled":""}>×</button></div></div>`).join("")||'<p style="padding:15px 0;color:var(--muted)">No matching documents.</p>';
 document.querySelectorAll("[data-delete]").forEach(b=>b.onclick=()=>confirmDialog("Remove document?","This removes the document and its chunks from the active knowledge base.",async()=>{try{await api("/api/documents/"+b.dataset.delete,{method:"DELETE"});toast("Document removed.");await refresh()}catch(e){toast(e.message,true)}}));
 document.querySelectorAll("[data-ask-doc]").forEach(b=>b.onclick=()=>{newChat();filter=[b.dataset.askDoc];renderFilter();$("question").focus()});
}
async function uploadFiles(files){
 if(!files.length)return;
 $("uploadButton").disabled=true;$("browseButton").disabled=true;
 for(let f of files){try{const form=new FormData();form.append("file",f);const result=await api("/api/documents",{method:"POST",body:form});toast(result.duplicate?`${f.name} is already indexed.`:`${f.name}: indexed ${result.chunks} chunks.`)}catch(e){toast(f.name+": "+e.message,true)}}
 await refresh();$("uploadButton").disabled=stats.uploads_enabled===false;$("browseButton").disabled=stats.uploads_enabled===false;$("fileInput").value="";
}
function confirmDialog(title,text,action){$("confirmTitle").textContent=title;$("confirmText").textContent=text;confirmAction=action;$("confirmDialog").showModal()}
async function runEval(){
 $("runEvaluation").disabled=true;$("downloadEval").disabled=true;$("evalResults").innerHTML='<div class="empty-panel"><div class="loading" style="justify-content:center"><i></i><i></i><i></i></div><h2>Running benchmark…</h2><p>Retrieving and evaluating each test question.</p></div>';
 try{lastEval=await post("/api/evaluate",{strategy:$("evalStrategy").value,use_llm:$("evalLLM").checked});renderEval(lastEval);$("downloadEval").disabled=false;toast("Evaluation complete.")}
 catch(e){$("evalResults").innerHTML=`<div class="empty-panel"><h2>Evaluation failed</h2><p>${esc(e.message)}</p></div>`;toast(e.message,true)}
 finally{$("runEvaluation").disabled=false}
}
function renderEval(r){const m=r.metrics;const metrics=[["Retrieval hit@5",m.retrieval_hit_at_5,"Expected evidence in top 5"],["Answer correctness",m.answer_correctness,"Expected terms present"],["Citation accuracy",m.citation_accuracy,"Correct source and evidence"],["Quote groundedness",m.groundedness,"Exact source quote check"],["MRR@5",m.mrr_at_5,"Mean reciprocal rank"],["Abstention accuracy",m.abstention_accuracy,"Out-of-scope test cases"]];$("evalResults").innerHTML=`<div class="metric-grid">${metrics.map(([n,v,s])=>metric(n,(v*100).toFixed(1)+"%",s)).join("")}</div><div class="panel"><div class="panel-heading"><div><h2>Benchmark results · ${r.total} cases</h2><p>${esc(r.mode)} · ${esc(r.strategy)} · Average latency ${m.avg_latency_ms} ms</p><p>Actual engines: ${esc(Object.entries(r.mode_breakdown||{}).map(([a,b])=>a+": "+b).join(" · "))}</p></div></div><div class="table-wrap"><table class="test-table"><thead><tr><th>Question / expected answer</th><th>Answer</th><th>Source</th><th>Rank</th><th>Latency</th></tr></thead><tbody>${r.cases.map(c=>`<tr class="test-row"><td><b>${esc(c.question)}</b><br><small>${esc(c.category)} · Expected: ${esc(c.expected)}</small><details><summary>View actual response</summary><p>${esc(c.answer)}</p></details></td><td><span class="${c.correct?"pill-pass":"pill-fail"}">${c.correct?"Pass":"Fail"}</span></td><td><span class="${c.source_correct?"pill-pass":"pill-fail"}">${c.source_correct?"Pass":"Fail"}</span></td><td>${c.rank??"—"}</td><td>${c.latency_ms} ms</td></tr>`).join("")}</tbody></table></div><p style="margin-top:16px">${esc(r.note)}</p></div>`}
$("chatForm").onsubmit=e=>{e.preventDefault();ask($("question").value)};
$("question").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();ask(e.target.value)}};
$("question").oninput=e=>{e.target.style.height="auto";e.target.style.height=Math.min(e.target.scrollHeight,130)+"px"};
document.querySelectorAll("[data-prompt]").forEach(b=>b.onclick=()=>ask(b.dataset.prompt));
document.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>showView(b.dataset.view));
$("newChat").onclick=newChat;
$("clearHistory").onclick=()=>{if(working)return toast("Wait for the current response.");confirmDialog("Clear conversations?","This clears the conversation history saved for your account in this browser.",()=>{sessions=[];current=null;persist();renderChat();toast("History cleared.")})};
$("themeToggle").onclick=()=>{document.body.classList.toggle("light");let light=document.body.classList.contains("light");save("finbase-theme",light?"light":"dark");$("themeToggle").textContent=light?"☀":"☾"};
$("mobileMenu").onclick=()=>$("sidebar").classList.toggle("open");
$("closeInspector").onclick=()=>{document.body.classList.add("inspector-closed");document.body.classList.remove("show-inspector")};
$("answerScope").onchange=e=>{scope=e.target.value;if(scope!=="policy")filter=[];save("finbase-answer-scope",scope);renderFilter()};
$("learningSearch").oninput=renderLearning;
async function loadLearning(){
 if(!learning.length){try{const res=await api("/api/education");learning=res.articles;$("learningCount").textContent=`${res.count} topics`;}catch(e){toast(e.message,true);return}}
 renderLearning();
}
function renderLearning(){
 const groups=["All",...new Set(learning.map(a=>a.category))];
 $("learningCategories").innerHTML=groups.map(c=>`<button class="learning-filter ${c===learningCategory?"active":""}" data-category="${esc(c)}">${esc(c)}</button>`).join("");
 document.querySelectorAll("[data-category]").forEach(b=>b.onclick=()=>{learningCategory=b.dataset.category;renderLearning()});
 const q=$("learningSearch").value.trim().toLowerCase();
 const items=learning.filter(a=>(learningCategory==="All"||a.category===learningCategory)&&(a.title+" "+a.category+" "+(a.aliases||[]).join(" ")).toLowerCase().includes(q));
 $("learningList").innerHTML=items.map(a=>`<button class="learning-card" data-article="${esc(a.id)}"><small>${esc(a.category)}</small><b>${esc(a.title)}</b><span>Read explanation ↗</span></button>`).join("")||'<p style="color:var(--muted)">No matching topics. Try another search.</p>';
 document.querySelectorAll("[data-article]").forEach(b=>b.onclick=async()=>{try{selectedArticle=await api("/api/education/"+encodeURIComponent(b.dataset.article));$("articleTitle").textContent=selectedArticle.title;$("articleCategory").textContent=selectedArticle.section;$("articleBody").textContent=selectedArticle.text;$("articleReference").textContent=selectedArticle.reference_title+" ↗";$("articleReference").href=selectedArticle.url;$("articleDialog").showModal()}catch(e){toast(e.message,true)}});
}
$("askArticle").onclick=()=>{if(!selectedArticle)return;$("articleDialog").close();newChat();scope="education";save("finbase-answer-scope",scope);renderFilter();ask("Explain "+(selectedArticle.aliases?.[0]||selectedArticle.title))};
$("docSearch").oninput=renderDocs;$("uploadButton").onclick=$("browseButton").onclick=()=>$("fileInput").click();
$("fileInput").onchange=e=>uploadFiles(Array.from(e.target.files));
$("dropzone").ondragover=e=>{e.preventDefault();$("dropzone").classList.add("drag")};$("dropzone").ondragleave=()=>$("dropzone").classList.remove("drag");
$("dropzone").ondrop=e=>{e.preventDefault();$("dropzone").classList.remove("drag");uploadFiles(Array.from(e.dataTransfer.files))};
$("checkLLM").onclick=async()=>{const b=$("checkLLM");b.disabled=true;$("llmCheckResult").textContent="Testing model (this can take a moment)…";try{const r=await post("/api/llm/check",{});$("llmCheckResult").textContent=r.message;toast(r.message,!r.connected)}catch(e){$("llmCheckResult").textContent=e.message;toast(e.message,true)}finally{b.disabled=false}};
$("settingsButton").onclick=()=>{$("strategy").value=strategy;$("topK").value=k;$("kValue").textContent=k;$("settingsDialog").showModal()};
$("strategy").onchange=e=>{strategy=e.target.value;save("finbase-strategy",strategy);renderFilter()};$("topK").oninput=e=>{k=Number(e.target.value);$("kValue").textContent=k;save("finbase-k",k)};
$("docFilter").onclick=()=>{$("filterList").innerHTML=docs.map(d=>`<label class="filter-option"><input type="checkbox" value="${esc(d.id)}" ${filter.includes(d.id)?"checked":""}><span>${esc(d.title)}<small>${d.pages} pages</small></span></label>`).join("")||"<p>No documents indexed.</p>";$("filterDialog").showModal()};
$("applyFilter").onclick=()=>{filter=[...$("filterList").querySelectorAll("input:checked")].map(x=>x.value);if(filter.length)scope="policy";renderFilter();$("filterDialog").close()};
document.querySelectorAll(".close-dialog").forEach(b=>b.onclick=()=>b.closest("dialog").close());
$("confirmYes").onclick=()=>{$("confirmDialog").close();let a=confirmAction;confirmAction=null;a?.()};
$("runEvaluation").onclick=$("runEvaluationEmpty").onclick=runEval;
$("downloadEval").onclick=()=>{if(!lastEval)return;const blob=new Blob([JSON.stringify(lastEval,null,2)],{type:"application/json"});let u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download="finbase-evaluation.json";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();newChat()}});
$("accountButton").onclick=()=>{$("sidebar").classList.add("open");$("accountName").scrollIntoView({block:"nearest"});$("logoutButton").focus()};
$("logoutButton").onclick=async()=>{try{await post("/api/auth/logout",{});location.replace("/signin")}catch(e){toast(e.message,true)}};
async function initialize(){
 try{const r=await api("/api/auth/me");user=r.user;historyKey="finbase-sessions-v2-"+user.id;sessions=safeStore(historyKey,[]);if(!Array.isArray(sessions))sessions=[];
 $("accountAvatar").textContent=initials();$("accountName").textContent=user.name;$("accountEmail").textContent=user.email;$("accountName").title=user.name;$("accountEmail").title=user.email;
 renderHistory();renderFilter();await refresh();renderChat();
 }catch(e){toast(e.message,true)}
}
initialize();

// Dated product examples are server-owned, never represented as live quotes.
let loanProducts=[];
const rupees=new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:0});
async function loadLoans(){
 if(!loanProducts.length){
  try{loanProducts=(await api("/api/loans")).products}
  catch(e){$("loanProducts").textContent="Unable to load loans. "+e.message;return}
 }
 $("loanProducts").innerHTML=loanProducts.map(p=>`<article class="loan-card"><div class="loan-card-head"><div class="loan-card-icon">₹</div><div><h3>${esc(p.name)}</h3><small>${p.date?"SBI published example":"General banking guide"}</small></div></div><div class="loan-rate">${esc(p.rate)}</div><small class="loan-date">${p.date?"Source: "+esc(p.date):"No verified universal percentage"}</small><p>${esc(p.details)}</p><div class="loan-card-actions"><button class="outline-button" data-loan-topic="${esc(p.topic_id)}">Eligibility & application ↗</button>${p.example_rate!==null?`<button class="quiet-button" data-loan-example="${esc(p.example_rate)}">Estimate EMI</button>`:""}<a href="${esc(p.url)}" target="_blank" rel="noopener">Official reference ↗</a></div></article>`).join("");
 document.querySelectorAll("[data-loan-topic]").forEach(b=>b.onclick=()=>{const p=loanProducts.find(x=>x.topic_id===b.dataset.loanTopic);if(p)askLoan("How do I apply for a "+p.name.replace(" / MSME","")+"?")});
 document.querySelectorAll("[data-loan-example]").forEach(b=>b.onclick=()=>{$("loanRate").value=b.dataset.loanExample;calculateLoan();$("loanAmount").focus();$("loanAmount").scrollIntoView({behavior:"smooth",block:"center"})});
 calculateLoan();
}
function askLoan(question){if(working)return toast("Wait for the current response.");newChat();scope="auto";save("finbase-answer-scope",scope);renderFilter();ask(question)}
$("askLoanGeneral").onclick=()=>askLoan("How to take a loan and what are the interest rates for different types?");
function calculateLoan(){
 const p=$("loanAmount").valueAsNumber,annual=$("loanRate").valueAsNumber,n=$("loanMonths").valueAsNumber;
 if(!(Number.isFinite(p)&&p>=1&&p<=1e9&&Number.isFinite(annual)&&annual>=0&&annual<=100&&Number.isInteger(n)&&n>=1&&n<=480)){
  $("loanCalcError").textContent="Enter a positive amount (up to ₹100 crore), a rate from 0–100%, and 1–480 whole months.";
  ["emiValue","principalValue","interestValue","totalValue"].forEach(id=>$(id).textContent="—");
  $("loanPrincipalBar").style.width="0%";$("loanInterestBar").style.width="0%";return;
 }
 $("loanCalcError").textContent="";
 const r=annual/1200,emi=r===0?p/n:p*r/(-Math.expm1(-n*Math.log1p(r))),total=emi*n,interest=Math.max(0,total-p);
 $("emiValue").textContent=rupees.format(emi);$("principalValue").textContent=rupees.format(p);$("interestValue").textContent=rupees.format(interest);$("totalValue").textContent=rupees.format(total);
 $("loanPrincipalBar").style.width=100*p/total+"%";$("loanInterestBar").style.width=100*interest/total+"%";
}
["loanAmount","loanRate","loanMonths"].forEach(id=>$(id).addEventListener("input",calculateLoan));
