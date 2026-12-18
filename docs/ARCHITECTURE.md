# System Architecture & Engineering Specification

## 1. Problem Formulation

Given a corpus of heterogeneous documents $\mathcal{D} = \{d_1, d_2, \dots, d_m\}$ where each document carries metadata $(t_{\text{pub}}, \alpha_{\text{auth}})$ representing publication timestamp and source authority tier, and a user query $q$:

Standard RAG estimates $P(y \mid q, \text{TopK}(\mathcal{D}))$ directly in a single generative pass. When $\text{TopK}(\mathcal{D})$ contains mutually inconsistent propositions $p_i$ and $p_j$, single-pass generation suffers from:
1. **Silent Averaging / Hallucination:** Blending incompatible figures or policies without surfacing the conflict.
2. **Temporal Blindness:** Failing to distinguish an active policy amendment from an older baseline or a retrospective citation.
3. **Citation Drift:** Attaching valid document IDs to unsupported or altered numerical assertions.

**Veritas Conflict Engine** decomposes synthesis into explicit, verifiable stages:

$$\text{Retrieve}_{\text{RRF}}(q) \longrightarrow \text{ExtractClaims}_{\text{verified}} \longrightarrow \text{PruneAndCluster} \longrightarrow \text{AdjudicateRelations} \longrightarrow \text{SynthesizeAndVerify}$$

---

## 2. Storage & Relational Provenance Schema

PostgreSQL serves as the unified transactional, lexical, and vector store—eliminating dual-write consistency bugs between a relational DB and an external vector database.

### Core Tables

- **`documents`**
  - `id` (`UUID`, PK)
  - `title` (`TEXT`), `source_type` (`VARCHAR`: policy, report, filing, memo)
  - `published_date` (`DATE`, nullable)
  - `authority_tier` (`SMALLINT`, 1 = primary/authoritative $\dots$ 5 = secondary/commentary)
  - `file_hash` (`CHAR(64)`, unique SHA-256 for idempotent deduplication)
  - `status` (`VARCHAR`: `processing`, `indexed`, `failed`)
- **`chunks`**
  - `id` (`UUID`, PK), `document_id` (`UUID`, FK $\rightarrow$ `documents.id` ON DELETE CASCADE)
  - `chunk_index` (`INT`), `page_num` (`INT`, nullable), `section_heading` (`TEXT`, nullable)
  - `content` (`TEXT`)
  - `search_vector` (`TSVECTOR`, indexed via `GIN`)
  - `embedding` (`VECTOR(384)`, indexed via `HNSW (embedding vector_cosine_ops)`)
- **`claims`**
  - `id` (`UUID`, PK), `query_session_id` (`UUID`, FK), `chunk_id` (`UUID`, FK $\rightarrow$ `chunks.id`)
  - `claim_text` (`TEXT`), `subject` (`TEXT`), `predicate` (`TEXT`), `temporal_scope` (`TEXT`, nullable)
  - `verbatim_quote` (`TEXT`), `quote_match_ratio` (`FLOAT`), `extracted_at` (`TIMESTAMPTZ`)
- **`claim_relations`**
  - `id` (`UUID`, PK), `query_session_id` (`UUID`, FK)
  - `claim_a_id` (`UUID`, FK), `claim_b_id` (`UUID`, FK)
  - `similarity_score` (`FLOAT`)
  - `relation_type` (`VARCHAR`: `SUPPORTS`, `CONTRADICTS`, `SUPERSEDES`, `UNRELATED`)
  - `explanation` (`TEXT`), `confidence` (`FLOAT`)
- **`query_logs`**
  - `id` (`UUID`, PK), `query` (`TEXT`), `verdict_json` (`JSONB`)
  - `total_pairs` (`INT`), `pruned_pairs` (`INT`), `llm_calls` (`INT`)
  - `latency_ms` (`INT`), `prompt_tokens` (`INT`), `completion_tokens` (`INT`), `provider_used` (`VARCHAR`), `created_at` (`TIMESTAMPTZ`)

---

## 3. Core Algorithmic & Systems Trade-Offs

### 3.1 SQL-Native Reciprocal Rank Fusion (RRF)

Dense embeddings excel at semantic paraphrase matching, while lexical search excels at exact identifiers, dates, clause numbers, and acronyms. Both rankings execute inside a single PostgreSQL CTE:

$$\text{RRF}(c) = \frac{1}{k + r_{\text{vector}}(c)} + \frac{1}{k + r_{\text{lexical}}(c)}, \quad k = 60$$

- **Note on Lexical Scoring:** Native PostgreSQL `tsvector` + `ts_rank_cd` computes cover-density term frequency/proximity rather than corpus-IDF BM25. Fusing `ts_rank_cd` rank positions with `pgvector` cosine distance rank positions via RRF makes the fusion invariant to raw score calibration differences while preserving zero external extension dependencies beyond `pgvector`.

### 3.2 Reducing $O(N^2)$ Pairwise Conflict Detection to $O(C)$

If $K = 12$ retrieved chunks produce $N = 36$ atomic claims, exhaustive pairwise evaluation requires $\binom{36}{2} = 630$ comparisons.

Veritas applies a **Two-Stage Pruning & Contention Clustering** step:
1. **In-Process ONNX Embedding:** All $N$ atomic claims are embedded in one CPU batch (`FastEmbed` `BAAI/bge-small-en-v1.5`, ~10–20ms, \$0 API cost).
2. **Cosine Similarity Filtering:** Compute the symmetric $N \times N$ cosine matrix $S = E E^\top$. Pairs from distinct documents with $S_{ij} < \tau$ (default $\tau = 0.58$) are deterministically pruned as `UNRELATED`.
3. **Connected-Component Contention Clustering:** Remaining candidate edges $(i, j)$ form a sparse graph whose connected components (capped via minimum-cut / top-similarity neighborhood) define coherent topical contention clusters $C_1, \dots, C_m$ (typically $2 \le m \le 5$). Each cluster is adjudicated in a single structured LLM call.

### 3.3 Deterministic Two-Tier Provenance Verification

To prevent citation hallucination without paying for an extra LLM judge pass:
1. **Extraction Span Gate:** Each claim's `verbatim_quote` undergoes whitespace/punctuation normalization and substring / longest-contiguous-block matching against `chunk.content`. Claims below `QUOTE_VERIFICATION_MIN_RATIO` (`0.90`) are rejected prior to conflict detection.
2. **Synthesis Claim Binding:** Every verdict sentence references explicit `claim_id`s. A deterministic post-processor verifies that every referenced `claim_id` exists in the verified session set and maps cleanly back to `(document_id, title, page_num, verbatim_quote)`.

### 3.4 Server-Side Provider Failover

Free and open-weights inference tiers impose strict RPM/TPM ceilings. The backend `LLMClient` wraps structured Pydantic schema generation behind an automatic retry/failover policy:
- Primary attempt executes against `PRIMARY_LLM_PROVIDER` (`Groq` running `llama-3.3-70b-versatile`).
- On `HTTP 429` (rate limit), network timeout, or `5xx`, the adapter transparently fails over to `FALLBACK_LLM_PROVIDER` (`Gemini Flash` or local `Ollama`) and records `provider_used` in `query_logs` for observability.
