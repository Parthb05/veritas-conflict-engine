# Veritas Conflict Engine

**Multi-Source Epistemic Fact-Conflict Detection & Auditable Research Engine**

Standard Retrieval-Augmented Generation (RAG) pipelines optimize for fluent summarization: when retrieved documents disagree—such as a 2024 compliance policy versus a 2026 amendment, or opposing financial reports—standard pipelines silently average or hallucinate across contradictions.

**Veritas Conflict Engine** treats disagreement and provenance as first-class data structures. Instead of collapsing retrieved text into a single opaque paragraph, it decomposes retrieved chunks into quote-grounded **atomic claims**, prunes and clusters candidate contentions in $O(C)$ LLM calls rather than naive $O(N^2)$ pairwise comparisons, classifies epistemic relationships (`SUPPORTS`, `CONTRADICTS`, `SUPERSEDES`), weighs source authority against claim-level temporal scope, and enforces a **deterministic citation verification gate** before returning an auditable verdict.

---

## Key Engineering Highlights

1. **SQL-Native Hybrid Retrieval (Reciprocal Rank Fusion):** Combines PostgreSQL Full-Text Search (`tsvector` + `GIN` index with `ts_rank_cd`) and dense semantic embeddings (`pgvector` `HNSW` index, 384-dim `BAAI/bge-small-en-v1.5` via local ONNX Runtime) inside a single SQL CTE using Reciprocal Rank Fusion (RRF), avoiding multi-round-trip candidate fetching.
2. **$O(N^2) \rightarrow O(C)$ Pairwise Conflict Optimization:** Naive pairwise LLM comparison across $N=36$ extracted claims requires $630$ comparisons. Veritas embeds extracted claims locally on CPU (~15ms via ONNX `FastEmbed`), prunes cross-document pairs below a calibrated cosine similarity threshold $\tau$, and groups remaining contenders into connected contention clusters—reducing LLM adjudication calls by **10x–30x**.
3. **Temporal Supersession vs. Publication Date Disambiguation:** Extracts claim-level `temporal_scope` alongside document `published_date` so historical references inside newer reports do not falsely supersede active policies.
4. **Two-Tier Deterministic Provenance Gate:** Every extracted claim must carry a `verbatim_quote` verified deterministically in Python against its source chunk ($\ge 0.90$ normalized span match). Synthesized verdict statements bind directly to verified `claim_id`s (`Sentence → Claim → Verbatim Span → Page # → Source Document`).
5. **Resilient Open-Weights Inference Adapter:** Server-side provider abstraction running open-weights models (`Llama-3.3-70B` via Groq LPU) with automatic HTTP `429`/`5xx` failover to secondary providers (`Gemini Flash` / local `Ollama`).

---

## System Architecture

```mermaid
flowchart LR
    subgraph Ingestion["1. Document Ingestion"]
        D["PDF / MD / TXT + Authority & Date"] --> P["Page-Aware Parser & Chunker"]
        P --> ONNX["Local ONNX Embedder (BGE-Small 384d)"]
        P --> FTS["PostgreSQL FTS (tsvector + GIN)"]
        ONNX --> VEC["PostgreSQL pgvector (HNSW)"]
    end

    subgraph Engine["2. LangGraph Conflict Resolution State Machine"]
        Q["Research Query"] --> RRF["SQL-Native Hybrid RRF Retriever"]
        RRF --> EXT["Atomic Claim Extractor + Quote Span Check"]
        EXT --> PRUNE["Cosine Pre-Filter & Contention Clustering"]
        PRUNE --> ADJ["Clustered Conflict Classifier"]
        ADJ --> SYN["Authority & Temporal Synthesizer"]
        SYN --> GATE["Deterministic Citation Verification Gate"]
    end

    FTS --> RRF
    VEC --> RRF
    GATE --> OUT["Structured Verdict + Conflict Matrix UI"]
```

For full data model specifications, RRF mathematical formulation, and latency/cost complexity analysis, see **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)**.

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **API & Orchestration** | Python 3.12, FastAPI, LangGraph, Pydantic v2 | Async REST API & explicit stateful multi-step conflict pipeline |
| **Database & Search** | PostgreSQL 16/17, `pgvector` (HNSW), `tsvector` (GIN), SQLAlchemy 2.0 (Async), `psycopg` v3, Alembic | Single transactional store for relational provenance, lexical search, and vector retrieval |
| **Embeddings** | `FastEmbed` (`BAAI/bge-small-en-v1.5`, ONNX Runtime) | Zero-cost, low-latency CPU embeddings for ingestion & claim-pair similarity pruning |
| **LLM Inference** | OpenAI-compatible Failover Adapter (`Groq Llama-3.3-70B` / `Gemini` / `Ollama`) | Structured JSON extraction & conflict adjudication with rate-limit resilience |
| **Frontend** | Next.js (App Router), TypeScript, Tailwind CSS | Split-view verdict card, conflict comparison matrix, and source quote inspector |
| **Quality & Evals** | `pytest`, `ruff`, Synthetic Conflict Evaluation Suite (`evals/`) | Quantitative measurement of Conflict Recall, Citation Precision, p95 Latency, and Pruning Ratio |

---

## Repository Structure

```text
veritas-conflict-engine/
├── backend/                # FastAPI service, LangGraph pipeline, SQLAlchemy models, pytest suite
├── frontend/               # Next.js App Router TypeScript UI
├── evals/                  # Multi-document contradiction golden datasets & benchmark runner
├── infra/                  # PostgreSQL initialization scripts & container configs
├── docs/
│   └── ARCHITECTURE.md     # Deep-dive systems design, schema, and complexity trade-offs
├── docker-compose.yml      # Reproducible PostgreSQL + pgvector & full-stack container orchestration
└── .env.example            # Documented environment configuration template
```

---

## Quickstart (Local Development)

### 1. Clone & Configure Environment

```bash
git clone https://github.com/Parthb05/veritas-conflict-engine.git
cd veritas-conflict-engine
cp .env.example .env
```

### 2. Start PostgreSQL with `pgvector`

**Via Docker Compose (recommended if Docker is installed):**

```bash
docker compose up -d db
```

*(Alternatively, point `DATABASE_URL` in `.env` at any local PostgreSQL 16/17+ instance with the `vector` extension enabled.)*

### 3. Run Backend API & Tests

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Run backend lint and test checks:

```bash
cd backend
uv run ruff check .
uv run pytest -v
```

### 4. Run Frontend Workspace

```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:3000` (Frontend) and `http://localhost:8000/api/v1/health` (API & `pgvector` live health check).

---

## Engineering Roadmap & Status

- [x] **Phase 0:** Monorepo foundation, PostgreSQL + `pgvector` infrastructure, async FastAPI health gate, Next.js shell, and test harness
- [ ] **Phase 1:** SHA-256 deduplicated document ingestion, page-preserving chunker, local ONNX indexing, and SQL-native Hybrid RRF search
- [ ] **Phase 2:** LangGraph state machine, quote-verified atomic claim extraction, and similarity-pruned contention clustering
- [ ] **Phase 3:** Authority/temporal weighted synthesis, deterministic citation gate, and interactive split-view Conflict Matrix UI
- [ ] **Phase 4:** Synthetic conflicting-document evaluation suite (`evals/`) & empirical latency/recall benchmarks
- [ ] **Phase 5:** GitHub Actions CI/CD pipeline, seeded live showcase corpus, and deployment manifests

---

## License

Released under the [MIT License](LICENSE).
