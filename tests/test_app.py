"""Offline integration and regression tests. No paid API required."""
import io,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from fastapi.testclient import TestClient
from app.rag import Corpus,chunk_document
from app.generator import answer,llm_generate
from app import main

class FinBaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.old=main.STORE;main.STORE=Path(cls.tmp.name)
        cls.client=TestClient(main.app);cls.client.__enter__()
        r=cls.client.post("/api/auth/signup",json={"name":"Demo Tester","email":"tester@example.test","password":"test-password-123"})
        assert r.status_code==201,r.text
    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None);main.STORE=cls.old;cls.tmp.cleanup()
    def setUp(self):
        main.limits=main.RateLimit()
    def test_rate_limits(self):
        limiter=main.RateLimit()
        self.assertTrue(limiter.allow("account",2,60));self.assertTrue(limiter.allow("account",2,60));self.assertFalse(limiter.allow("account",2,60))
        self.assertTrue(limiter.allow("another",2,60))
    def test_account_workflow(self):
        guest=TestClient(main.app)
        self.assertEqual(guest.get("/api/chat").status_code,401)
        self.assertEqual(guest.post("/api/chat",json={"question":"KYC"}).status_code,401)
        self.assertEqual(guest.get("/",follow_redirects=False).headers["location"],"/signin")
        self.assertEqual(guest.get("/signup").status_code,200)
        data={"email":"test2@example.test","name":"Second Account","password":"unique-secret-123"}
        r=guest.post("/api/auth/signup",json=data);self.assertEqual(r.status_code,201,r.text)
        self.assertIn("httponly",r.headers["set-cookie"].lower());self.assertIn("samesite=strict",r.headers["set-cookie"].lower())
        self.assertEqual(guest.get("/api/auth/me").json()["user"]["name"],"Second Account")
        self.assertEqual(guest.get("/",follow_redirects=False).status_code,200)
        self.assertEqual(guest.post("/api/auth/logout",json={}).status_code,200)
        self.assertEqual(guest.get("/api/auth/me").status_code,401)
        self.assertEqual(guest.post("/api/auth/signin",json={"email":data["email"],"password":"wrong"}).status_code,401)
        self.assertEqual(guest.post("/api/auth/signin",json=data).status_code,200)
        self.assertEqual(guest.post("/api/auth/signup",json=data).status_code,409)
        self.assertEqual(guest.post("/api/chat",json={"question":"KYC"},headers={"Origin":"https://other.example"}).status_code,403)
        self.assertNotEqual(guest.get("/api/auth/me").json()["user"]["id"],self.client.get("/api/auth/me").json()["user"]["id"])
        guest.close()
    def test_short_topic_questions(self):
        for question,expected,file in [("What is KYC","Aadhaar OTP","sample_6.pdf"),("KYC","Full KYC","sample_6.pdf"),("Waht is UPI","UPI","sample_2.pdf"),("What is FD","Fixed Deposit","sample_1.pdf")]:
            r=answer(main.corpus,question,use_llm=False)
            self.assertFalse(r["abstained"],r);self.assertIn(expected,r["answer"]);self.assertEqual(r["sources"][0]["filename"],file)
        self.assertTrue(answer(main.corpus,"what is computer",use_llm=False)["abstained"])
        self.assertTrue(answer(main.corpus,"what is KYC",doc_ids=[next(d["id"] for d in main.corpus.list() if d["filename"]=="sample_2.pdf")],use_llm=False)["abstained"])
    def test_education_catalog_and_definitions(self):
        from app.education import ARTICLES
        catalog=self.client.get("/api/education").json()
        self.assertEqual(catalog["count"],len(ARTICLES));self.assertGreaterEqual(len(ARTICLES),60)
        for article in ARTICLES:
            q="What is "+article.aliases[0]
            r=answer(main.corpus,q,use_llm=False,scope="auto")
            self.assertFalse(r["abstained"],q);self.assertEqual(r["answer_type"],"education",q)
            self.assertEqual(r["sources"][0]["id"],article.id,q)
            self.assertEqual(r["sources"][0]["kind"],"education")
            self.assertTrue(r["sources"][0]["url"].startswith("https://"))
            self.assertIn(r["sources"][0]["quote"],r["sources"][0]["text"])
        a=self.client.get("/api/education/net-banking").json()
        self.assertIn("official website",a["text"])
        self.assertEqual(self.client.get("/api/education/nonexistent").status_code,404)
    def test_banking_chat_auto_modes_and_isolation(self):
        with patch.dict(os.environ,{"LLM_BASE_URL":"","LLM_API_KEY":"","GROQ_API_KEY":"","OPENAI_API_KEY":""}):
            queries=[("what is net banking","official website"),("What is netbanking?","internet banking"),("What is NEFT?","settlement batches"),("What is RTGS?","real-time"),("What is RD?","regular amount"),("What is CIBIL score?","credit risk"),("What is EMI?","Equated Monthly Instalment"),("What is KYC?","Know Your Customer"),("waht is net banikng","internet banking")]
            for q,term in queries:
                r=self.client.post("/api/chat",json={"question":q}).json()
                self.assertFalse(r["abstained"],q); self.assertEqual(r["answer_type"],"education",q);self.assertIn(term.lower(),r["answer"].lower(),q)
            r=self.client.post("/api/chat",json={"question":"What is net banking?","scope":"policy"}).json();self.assertTrue(r["abstained"])
            r=self.client.post("/api/chat",json={"question":"What is the foreign currency markup on the FinBase Luxe card?"}).json();self.assertEqual(r["answer_type"],"policy");self.assertIn("1.50%",r["answer"])
            r=self.client.post("/api/chat",json={"question":"What is the current SBI home loan rate today?"}).json();self.assertEqual(r["answer_type"],"education");self.assertIn("No verified policy answer",r["generation_note"])
            self.assertIn("7.50%",r["answer"]);self.assertIn("not a live quote",r["answer"]);self.assertIn("SBI",r["answer"])
            for q in ["What is my account balance?","What is computer science?","What is a river bank?","Hack a bank"]:
                r=self.client.post("/api/chat",json={"question":q}).json();self.assertTrue(r["abstained"],q)
            r=self.client.post("/api/chat",json={"question":"Difference between NEFT and RTGS and IMPS"}).json();self.assertFalse(r["abstained"]);self.assertEqual(len(r["sources"]),3)
            self.assertEqual(self.client.post("/api/chat",json={"question":"KYC","scope":"invalid"}).status_code,400)
    def test_loan_center_catalog_and_procedures(self):
        catalog=self.client.get("/api/loans").json()
        self.assertEqual(len(catalog["products"]),9)
        self.assertEqual(catalog["checked"],"2026-12-25")
        self.assertEqual(len([p for p in catalog["products"] if p["rate_id"]]),6)
        self.assertTrue(all(p["date"] and p["url"].startswith("https://sbi.bank.in/") for p in catalog["products"] if p["rate_id"]))
        self.assertEqual(TestClient(main.app).get("/api/loans").status_code,401)
        for q,expected in [
            ("how to take lone",["HOW TO TAKE A LOAN","10.00%–15.00%","7.50%","9.65%"]),
            ("how can i take education lone without property",["ELIGIBILITY","DOCUMENTS TO PREPARE","HOW TO APPLY","9.65%"]),
            ("what percentage of different loan types",["10.00%–15.00%","8.55%","10.25%","1.00 percentage point"]),
            ("car lone intrest precentage",["8.55%","15.75%"]),
            ("how to get business loan",["cash flow","HOW TO APPLY","no single business-loan percentage"]),
            ("how can i take a gold loan",["HOW TO APPLY","10.25%"]),
            ("how to apply for loan against fixed deposit",["lien","1.00 percentage point"]),
            ("how to open a savings account",["STEP-BY-STEP","KYC"]),
            ("bank full details",["DEPOSITS","LOANS","DIGITAL SERVICE"]),
            ("how to take loan for study abroad",["co-borrower","9.65%"]),
            ("how to take agriculture loan",["crop","HOW TO APPLY"]),
            ("what is the SBI FD interest rate",["6.50%","15 December 2026"]),
            ("what is the savings account interest rate",["2.50%","15 June 2025"]),
        ]:
            r=answer(main.corpus,q,use_llm=False,scope="auto")
            self.assertFalse(r["abstained"],q);self.assertEqual(r["answer_type"],"education",q)
            for term in expected:self.assertIn(term.lower(),r["answer"].lower(),q)
            self.assertTrue(all(x["kind"]=="education" and x["quote"] in x["text"] for x in r["sources"]),q)
        r=answer(main.corpus,"What are HDFC home loan interest rates?",scope="auto",use_llm=False)
        self.assertNotIn("7.50%",r["answer"]);self.assertIn("No verified policy answer",r["generation_note"])
        r=answer(main.corpus,"What is the FinBase personal loan interest rate?",scope="auto",use_llm=False)
        self.assertEqual(r["answer_type"],"policy");self.assertIn("10.49%",r["answer"])
        self.assertTrue(all(x["filename"]=="sample_5.pdf" for x in r["sources"]))
        r=answer(main.corpus,"How to apply for a FinBase personal loan?",scope="auto",use_llm=False)
        self.assertIn("₹25,000",r["answer"]);self.assertIn("720",r["answer"]);self.assertEqual(r["answer_type"],"policy")
        r=answer(main.corpus,"What is FinBase home loan interest rate?",scope="auto",use_llm=False)
        self.assertEqual(r["answer_type"],"education");self.assertIn("not FinBase policy",r["answer"])
        r=answer(main.corpus,"how to take lone",scope="education",use_llm=False)
        self.assertFalse(r["abstained"])
        # The optional provider is deliberately bypassed for detailed loan guides.
        with patch.dict(os.environ,{"LLM_BASE_URL":"https://example.invalid","LLM_API_KEY":"test"}):
            with patch("app.generator.llm_generate",side_effect=AssertionError("local guide must not call provider")):
                self.assertFalse(answer(main.corpus,"how to take lone",scope="auto")["abstained"])
    def test_education_document_filter(self):
        doc_id=next(d["id"] for d in main.corpus.list() if d["filename"]=="sample_5.pdf")
        r=answer(main.corpus,"what is net banking",doc_ids=[doc_id],scope="auto",use_llm=False)
        self.assertTrue(r["abstained"]);self.assertEqual(r["sources"],[])
    def test_groq_provider_request_and_diagnostics(self):
        import httpx
        from app.generator import check_llm
        q="What is the foreclosure charge if I close my personal loan in 18 months?"
        hits=main.corpus.index.retrieve(q,5)
        quote="the applicable foreclosure charge is 3% of the outstanding principal balance plus 18% GST."
        good={"answer":"The charge is 3% plus 18% GST. [1]","citations":[{"id":1,"quote":quote}],"abstain":False}
        with patch.dict(os.environ,{"LLM_BASE_URL":"https://api.groq.com/openai/v1","LLM_MODEL":"openai/gpt-oss-120b","LLM_API_KEY":"fake-test-key"}):
            with patch("app.generator.httpx.Client") as c:
                post=c.return_value.__enter__.return_value.post
                response=post.return_value;response.status_code=200
                response.json.return_value={"choices":[{"message":{"content":json.dumps(good)}}]}
                r=llm_generate(q,hits);self.assertIsNotNone(r)
                params=post.call_args.kwargs["json"]
                self.assertEqual(params["response_format"]["type"],"json_schema");self.assertEqual(params["reasoning_effort"],"low");self.assertGreater(params["max_completion_tokens"],1000)
                response.json.return_value={"choices":[{"message":{"content":"OK"}}]};self.assertTrue(check_llm()["connected"]);self.assertGreater(post.call_args.kwargs["json"]["max_completion_tokens"],100)
                req=httpx.Request("POST","https://api.groq.com/openai/v1/chat/completions")
                response.raise_for_status.side_effect=httpx.HTTPStatusError("quota",request=req,response=httpx.Response(429,request=req))
                diagnostic={};self.assertIsNone(llm_generate(q,hits,diagnostic=diagnostic));self.assertEqual(diagnostic["code"],"http_429")
    def test_health_and_index(self):
        r=self.client.get("/api/health").json()
        self.assertEqual(r["documents"],6);self.assertEqual(r["pages"],152);self.assertGreater(r["chunks"],150)
    def test_document_list_shape(self):
        r=self.client.get("/api/documents")
        self.assertEqual(r.status_code,200)
        data=r.json()
        self.assertIsInstance(data["documents"],list)
        self.assertEqual(len(data["documents"]),6)
        self.assertEqual(data["document_count"],6)
        self.assertTrue(all("id" in d for d in data["documents"]))
    def test_unrelated_question_does_not_reuse_context(self):
        history=[
            {"role":"user","content":"My UPI transaction failed but money was deducted. When will I receive a refund?"},
            {"role":"assistant","content":"Failed UPI debits are automatically credited back within T+2 business days."}
        ]
        r=self.client.post("/api/chat",json={"question":"what is computer","history":history}).json()
        self.assertEqual(r["query"],"what is computer")
        self.assertTrue(r["abstained"],r)
        self.assertEqual(r["sources"],[])
        r=self.client.post("/api/chat",json={"question":"What is the foreign currency markup on the FinBase Luxe card?","history":history}).json()
        self.assertIn("1.50%",r["answer"])
        self.assertFalse(r["abstained"])
    def test_foreclosure_citation(self):
        r=self.client.post("/api/chat",json={"question":"What is the foreclosure charge if I close my personal loan in 18 months?"}).json()
        self.assertIn("3%",r["answer"]);self.assertFalse(r["abstained"]);self.assertEqual(r["sources"][0]["filename"],"sample_5.pdf")
        s=r["sources"][0];self.assertIn(s["quote"],s["text"]);self.assertEqual(self.client.get(s["url"].split("#")[0]).status_code,200)
    def test_follow_up(self):
        r=self.client.post("/api/chat",json={"question":"What about after 26 months?","history":[{"role":"user","content":"What is the foreclosure charge if I close my personal loan in 18 months?"}]}).json()
        self.assertIn("1.5%",r["answer"]);self.assertNotIn("prior to completing 24 months",r["answer"])
    def test_out_of_scope(self):
        for q in ("Who won the 1998 football world cup?","What is my account number?","What is the secret admin password?"):
            r=self.client.post("/api/chat",json={"question":q}).json();self.assertTrue(r["abstained"]);self.assertEqual(r["sources"],[])
    def test_upload_filter_delete(self):
        with patch.dict(os.environ,{"ALLOW_UPLOADS":"true"}):
            r=self.client.post("/api/documents",files={"file":("test.txt",b"Section 1: Widget insurance\nWidget insurance premium is 123 rupees per month.","text/plain")})
            self.assertEqual(r.status_code,200,r.text);doc=r.json()
            q=self.client.post("/api/chat",json={"question":"What is the widget insurance premium?","doc_ids":[doc["id"]]}).json()
            self.assertIn("123",q["answer"]);self.assertEqual(q["sources"][0]["doc_id"],doc["id"])
            dup=self.client.post("/api/documents",files={"file":("test.txt",b"Section 1: Widget insurance\nWidget insurance premium is 123 rupees per month.","text/plain")}).json()
            self.assertTrue(dup["duplicate"])
            self.assertEqual(self.client.delete("/api/documents/"+doc["id"]).status_code,200)
            self.assertEqual(self.client.get("/api/documents/"+doc["id"]+"/file").status_code,404)
    def test_input_validation(self):
        self.assertEqual(self.client.post("/api/chat",json={"question":"hello","k":99}).status_code,422)
        self.assertEqual(self.client.post("/api/chat",json={"question":"hello","strategy":"bogus"}).status_code,400)
        self.assertEqual(self.client.post("/api/documents",files={"file":("test.exe",b"invalid","application/octet-stream")}).status_code,400)
    def test_evaluation(self):
        r=self.client.post("/api/evaluate",json={}).json()
        self.assertGreaterEqual(r["total"],25);self.assertGreaterEqual(r["metrics"]["answer_correctness"],.8)
        self.assertGreaterEqual(r["metrics"]["retrieval_hit_at_5"],.8)
    def test_llm_connection_status(self):
        with patch.dict(os.environ,{"LLM_BASE_URL":"","LLM_API_KEY":"","OPENAI_API_KEY":"","GROQ_API_KEY":""}):
            h=self.client.get("/api/health").json()
            self.assertFalse(h["llm"]["configured"])
            self.assertFalse(self.client.post("/api/llm/check",json={}).json()["connected"])
            self.assertEqual(self.client.post("/api/evaluate",json={"use_llm":True}).status_code,400)
        with patch.dict(os.environ,{"LLM_BASE_URL":"http://127.0.0.1:11434/v1","LLM_MODEL":"llama3.2:3b","LLM_API_KEY":"ollama"}):
            with patch("app.generator.httpx.Client") as client:
                response=client.return_value.__enter__.return_value.post.return_value
                response.json.return_value={"choices":[{"message":{"content":"OK"}}]}
                self.assertTrue(self.client.post("/api/llm/check",json={}).json()["connected"])
    def test_llm_explicit_fallback_and_real_generation(self):
        q={"question":"What is the foreclosure charge if I close my personal loan in 18 months?"}
        quote="the applicable foreclosure charge is 3% of the outstanding principal balance plus 18% GST."
        with patch.dict(os.environ,{"LLM_BASE_URL":"http://127.0.0.1:11434/v1","LLM_MODEL":"llama3.2:3b","LLM_API_KEY":"ollama"}):
            with patch("app.generator.httpx.Client") as client:
                response=client.return_value.__enter__.return_value.post.return_value
                response.json.return_value={"choices":[{"message":{"content":json.dumps({"answer":"The charge is 3% plus 18% GST. [1]","citations":[{"id":1,"quote":quote}],"abstain":False})}}]}
                r=self.client.post("/api/chat",json=q).json()
                self.assertEqual(r["mode"],"LLM · llama3.2:3b")
                self.assertEqual(r["generation_note"],"")
                response.json.return_value={"choices":[{"message":{"content":"malformed response"}}]}
                r=self.client.post("/api/chat",json=q).json()
                self.assertEqual(r["mode"],"Local extractive fallback")
                self.assertTrue(r["generation_note"])
                self.assertIn("3%",r["answer"])
    def test_llm_validation_mock(self):
        hits=main.corpus.index.retrieve("What is the foreclosure charge if I close my personal loan in 18 months?",5)
        quote="the applicable foreclosure charge is 3% of the outstanding principal balance plus 18% GST."
        good={"answer":"The charge is 3% plus 18% GST. [1]","citations":[{"id":1,"quote":quote}],"abstain":False}
        bad={"answer":"The charge is 99%. [1]","citations":[{"id":1,"quote":quote}],"abstain":False}
        with patch.dict(os.environ,{"LLM_BASE_URL":"http://local.example/v1","LLM_MODEL":"test-model"}):
            with patch("app.generator.httpx.Client") as client:
                response=client.return_value.__enter__.return_value.post.return_value
                response.json.return_value={"choices":[{"message":{"content":json.dumps(good)}}]}
                self.assertIsNotNone(llm_generate("foreclosure",hits))
                response.json.return_value={"choices":[{"message":{"content":json.dumps(bad)}}]}
                self.assertIsNone(llm_generate("foreclosure",hits))

if __name__=="__main__":unittest.main()
