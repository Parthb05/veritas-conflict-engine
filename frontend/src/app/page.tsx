import { SystemHealthBadge } from "@/components/SystemHealthBadge";

const PIPELINE_STAGES = [
  {
    step: "01",
    title: "SQL-Native Hybrid Retrieval",
    detail:
      "Single-CTE Reciprocal Rank Fusion over PostgreSQL GIN tsvector lexical rankings and HNSW 384-d ONNX embeddings.",
  },
  {
    step: "02",
    title: "Quote-Verified Claim Extraction",
    detail:
      "Decomposes chunks into typed atomic claims with deterministic >=0.90 verbatim span verification before adjudication.",
  },
  {
    step: "03",
    title: "Contention-Clustered Conflict Engine",
    detail:
      "Prunes O(N²) candidate pairs via local ONNX cosine similarity and classifies SUPPORTS, CONTRADICTS, and SUPERSEDES.",
  },
  {
    step: "04",
    title: "Deterministic Provenance Gate",
    detail:
      "Binds every verdict sentence to verified claim IDs, page numbers, and source authority/temporal metadata.",
  },
];

export default function HomePage() {
  return (
    <main className="mx-auto max-w-6xl px-6 py-14">
      <header className="flex flex-col justify-between gap-4 border-b border-slate-800 pb-8 sm:flex-row sm:items-center">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
            Epistemic RAG Architecture
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-white">
            Veritas Conflict Engine
          </h1>
        </div>
        <SystemHealthBadge />
      </header>

      <section className="mt-10 rounded-2xl border border-slate-800 bg-slate-900/60 p-8">
        <h2 className="text-lg font-semibold text-white">
          Multi-Source Contradiction &amp; Supersession Workspace
        </h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-400">
          Unlike standard RAG pipelines that average conflicting evidence into a
          single hallucinated summary, Veritas surfaces cross-document factual
          disputes, separates claim temporal scope from publication date, and
          enforces deterministic source quote grounding.
        </p>

        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          {PIPELINE_STAGES.map((stage) => (
            <div
              key={stage.step}
              className="rounded-xl border border-slate-800/90 bg-slate-950/70 p-5"
            >
              <span className="font-mono text-xs font-semibold text-indigo-400">
                STAGE {stage.step}
              </span>
              <h3 className="mt-1 text-sm font-semibold text-slate-100">
                {stage.title}
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                {stage.detail}
              </p>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
