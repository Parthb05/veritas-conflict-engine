"use client";

import { useCallback, useEffect, useState } from "react";
import { DocumentManager } from "@/components/DocumentManager";
import { HybridSearchPanel } from "@/components/HybridSearchPanel";
import { SystemHealthBadge } from "@/components/SystemHealthBadge";
import { DocumentSummary, listDocuments } from "@/lib/api";

const PIPELINE_STAGES = [
  {
    step: "01",
    title: "SQL-Native Hybrid Retrieval",
    status: "LIVE",
    detail:
      "Single-CTE Reciprocal Rank Fusion over PostgreSQL GIN tsvector lexical rankings and HNSW 384-d ONNX embeddings.",
  },
  {
    step: "02",
    title: "Quote-Verified Claim Extraction",
    status: "PHASE 2",
    detail:
      "Decomposes chunks into typed atomic claims with deterministic >=0.90 verbatim span verification before adjudication.",
  },
  {
    step: "03",
    title: "Contention-Clustered Conflict Engine",
    status: "PHASE 2",
    detail:
      "Prunes O(N²) candidate pairs via local ONNX cosine similarity and classifies SUPPORTS, CONTRADICTS, and SUPERSEDES.",
  },
  {
    step: "04",
    title: "Deterministic Provenance Gate",
    status: "PHASE 3",
    detail:
      "Binds every verdict sentence to verified claim IDs, page numbers, and source authority/temporal metadata.",
  },
];

export default function HomePage() {
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);

  const refreshDocuments = useCallback(async () => {
    try {
      const items = await listDocuments();
      setDocuments(items);
    } catch {
      // Keep health badge as primary offline indicator
    } finally {
      setLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    void refreshDocuments();
  }, [refreshDocuments]);

  return (
    <main className="mx-auto max-w-6xl px-6 py-12">
      <header className="flex flex-col justify-between gap-4 border-b border-slate-800 pb-6 sm:flex-row sm:items-center">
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

      <div className="mt-8 grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <DocumentManager
            documents={documents}
            loading={loadingDocs}
            onRefresh={refreshDocuments}
          />
        </div>
        <div className="lg:col-span-7">
          <HybridSearchPanel />
        </div>
      </div>

      <section className="mt-8 rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
        <h2 className="text-sm font-semibold text-white">
          Pipeline Architecture
        </h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {PIPELINE_STAGES.map((stage) => (
            <div
              key={stage.step}
              className="rounded-xl border border-slate-800/90 bg-slate-950/70 p-4"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-semibold text-indigo-400">
                  STAGE {stage.step}
                </span>
                <span
                  className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                    stage.status === "LIVE"
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-slate-800 text-slate-400"
                  }`}
                >
                  {stage.status}
                </span>
              </div>
              <h3 className="mt-1.5 text-xs font-semibold text-slate-100">
                {stage.title}
              </h3>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
                {stage.detail}
              </p>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
