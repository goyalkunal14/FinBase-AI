# Five-minute submission video — talking points

**0:00–0:30 | Problem & demo introduction**
“FinBase AI is a financial customer support assistant that retrieves evidence from six supplied documents comprising 152 pages. Instead of answering from general knowledge, it cites the original source page and abstains when policy evidence is missing.”

**0:30–1:25 | Architecture and preprocessing**
Open the RAG Architecture view. Walk through PDF extraction, cleanup, heading-aware 250-word chunks with up to 40-word overlap, question-answer FAQ chunks, deduplication, metadata, SQLite storage and the rebuilt vector index. Explain rupee glyph normalization, page provenance, and table-extraction limitation.

**1:25–2:15 | Retrieval and model**
Explain TF-IDF word/character sparse embeddings and cosine similarity, BM25, coverage, FAQ reranking, and numeric conditions. Compare optional dense SentenceTransformer embeddings. Show settings for retrieval method and top-k. Explain that the real chat model requires the configured OpenAI-compatible endpoint, and show response mode (local extractive fallback versus actual LLM). Do not claim a live LLM result if none is configured.

**2:15–3:20 | Live demo**
Ask: “What is the foreclosure charge if I close my personal loan in 18 months?” Open citation and page. Follow with “What about after 26 months?” Show the updated evidence and policy terms. Ask a clearly unrelated question (weather in Paris) to show abstention. Open Knowledge base, demonstrate document-scoped query and upload if enabled.

**3:20–4:20 | Evaluation**
Open Evaluation, run the benchmark, demonstrate hit@5, MRR, correctness, quote-grounding, citation accuracy and abstention. Read the actual displayed scores (not a claim of universal correctness). Explain that expected substrings and exact quotes are automated proxy signals and direct FAQ overlap makes part of the test easier. Show per-case results and JSON export.

**4:20–5:00 | Trade-offs and future improvements**
Explain why local deterministic retrieval allows offline operation and avoids API cost, whereas a connected LLM provides natural answer synthesis. Mention relevance is not calibrated confidence, potential PDF table and internal section inconsistencies, persistent storage, authentication, human evaluation, and production security. End with GitHub and deployed URL after deployment.

Record in a single 5-minute screen capture using the actual running app; ensure browser tabs do not expose API keys or private data.
