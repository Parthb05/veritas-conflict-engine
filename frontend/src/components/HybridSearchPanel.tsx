"use client";

import { FormEvent, useState } from "react";
import { HybridSearchResponse, searchHybrid } from "@/lib/api";

export function HybridSearchPanel() {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(8);
  const [searching, setSearching] = useState(false);
  const [response, setResponse] = useState<HybridSearchResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (query.trim().length < 2) {
      setErrorMsg("Enter at least 2 characters to search.");
      return;
    }
    setSearching(true);
    setErrorMsg(null);
    try {
      const data = await searchHybrid({ query: query.trim(), topK });
      setResponse(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Search failed.");
    } finally {
      setSearching(false);
    }
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="font-mono text-xs font-semibold text-indigo-400">
            SQL-NATIVE RRF RETRIEVAL
          </span>
          <h2 className="mt-0.5 text-lg font-semibold text-white">
            Hybrid Search Inspector
          </h2>
        </div>
        {response && (
          <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 font-mono text-xs text-indigo-300">
            {response.total_hits} hits · {response.latency_ms}ms · k=
            {response.rrf_k}
          </span>
        )}
      </div>

      <form onSubmit={handleSearch} className="mt-5 flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search exact policy codes or semantic concepts..."
          className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
        />
        <select
          value={topK}
          onChange={(e) => setTopK(Number(e.target.value))}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
        >
          <option value={5}>Top 5</option>
          <option value={8}>Top 8</option>
          <option value={12}>Top 12</option>
        </select>
        <button
          type="submit"
          disabled={searching}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {searching ? "Searching..." : "Run Hybrid Search"}
        </button>
      </form>

      {errorMsg && (
        <p className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {errorMsg}
        </p>
      )}

      <div className="mt-6 space-y-3">
        {!response ? (
          <p className="text-xs text-slate-500">
            Execute a query to inspect how PostgreSQL{" "}
            <code className="text-slate-300">tsvector</code> lexical ranks and{" "}
            <code className="text-slate-300">pgvector</code> HNSW semantic
            ranks fuse via Reciprocal Rank Fusion.
          </p>
        ) : response.results.length === 0 ? (
          <p className="text-xs text-slate-400">
            No matching chunks found in the indexed corpus.
          </p>
        ) : (
          response.results.map((hit) => (
            <article
              key={hit.chunk_id}
              className="rounded-xl border border-slate-800 bg-slate-950/75 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-semibold text-slate-100">
                    {hit.document_title}
                  </span>
                  {hit.page_num !== null && (
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-slate-300">
                      p.{hit.page_num}
                    </span>
                  )}
                  {hit.section_heading && (
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-slate-300">
                      {hit.section_heading}
                    </span>
                  )}
                </div>
                <span className="font-mono text-xs font-semibold text-emerald-300">
                  RRF {hit.rrf_score.toFixed(4)}
                </span>
              </div>

              <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-slate-300">
                {hit.content}
              </p>

              <div className="mt-3 flex flex-wrap gap-3 font-mono text-[11px] text-slate-400">
                <span>
                  Vector Rank:{" "}
                  {hit.vector_rank !== null
                    ? `#${hit.vector_rank} (${hit.vector_similarity?.toFixed(3)})`
                    : "—"}
                </span>
                <span>
                  Lexical Rank:{" "}
                  {hit.lexical_rank !== null
                    ? `#${hit.lexical_rank} (${hit.lexical_score?.toFixed(3)})`
                    : "—"}
                </span>
                <span>Tier {hit.authority_tier}</span>
                <span>{hit.published_date ?? "undated"}</span>
              </div>
            </article>
          ))
        )}
      </div>
    </section>
  );
}
