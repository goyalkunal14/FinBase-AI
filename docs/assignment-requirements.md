# Assignment compliance and submission checklist

The supplied Word document specifies a financial RAG assistant, not an unrestricted general-purpose chatbot. These requirements are implemented:

| Assignment requirement | Implementation |
|---|---|
| Load provided financial documents | All six supplied PDFs, automatically indexed at startup |
| Preprocessing and chunking | Heading-aware cleaning, FAQ grouping/deduplication, ~250-word chunks and ~40-word overlap |
| Embeddings and vector storage | Sparse TF-IDF word/character vectors in an in-memory index; SQLite persists chunks and metadata; optional SentenceTransformer dense embeddings |
| Retrieval | Hybrid cosine + BM25 + coverage + FAQ reranking; top-k controls |
| Context → LLM → grounded answer | Real OpenAI-compatible provider adapter, including local Ollama; JSON response and exact quote/citation/numeric validation. Configure and verify a real model before submission. |
| Sources | Exact excerpts, reference numbers and original document page links |
| Follow-up questions | Explicit continuity cues and local conversation history |
| Missing knowledge | Abstention instead of an unsupported or unrelated answer |
| Evaluation | 35 curated test queries, retrieval hit@5/MRR, correctness, citation accuracy, quote-grounding and abstention; LLM evaluation with actual mode breakdown |
| Architecture documentation | RAG architecture tab and README |
| Bonus | Hybrid retrieval, query rewriting, reranking, conversation memory, multiple formats, document filters, logging, evaluation dashboard, Dockerization, integration tests |

## What you must demonstrate

1. Start with `start_ollama.bat` for the local Llama model, or configure an authorized hosted model via `.env` then use `start.bat`.
2. Create an account, sign in, and check Settings → Test model connection. Ask the 18-month foreclosure question. Confirm the response mode indicates the actual configured LLM. An extractive fallback is safe, but isn't evidence of live LLM generation.
3. Open an original PDF citation and ask a follow-up involving 26 months.
4. Ask "What is computer science?" Observe the explicit knowledge-base abstention (as required by the brief).
5. Run the LLM benchmark and inspect the actual engine breakdown. The attached benchmark is an offline local extractive report only.
6. Use the README to push to GitHub and deploy using Render. Public deployment requires an accessible hosted LLM endpoint or authorized API key; local Ollama cannot be reached from Render.
7. Record the short explanation using the included outline. Submit the actual GitHub and public URL. Do not claim deployment, a live LLM evaluation or recording is complete until you perform it.

For public hosting, confirm dataset publication authorization, use an appropriate private repository if required, disable document uploads and use durable account storage, production-grade authentication and distributed rate limiting before general production use.

## Added general education (v1.4)
The 83-topic learning guide is independent of the six assignment documents. Use **Policy only** for the required RAG demonstration and evaluation. Auto and Banking guide modes offer general banking education with a distinct badge and official reading references; no claims of live bank data.
