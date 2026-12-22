"use client";

import { FormEvent, useState } from "react";
import {
  DocumentSummary,
  SourceType,
  deleteDocument,
  uploadDocument,
} from "@/lib/api";

interface DocumentManagerProps {
  documents: DocumentSummary[];
  loading: boolean;
  onRefresh: () => Promise<void>;
}

const SOURCE_TYPES: SourceType[] = [
  "policy",
  "report",
  "filing",
  "memo",
  "other",
];

export function DocumentManager({
  documents,
  loading,
  onRefresh,
}: DocumentManagerProps) {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [sourceType, setSourceType] = useState<SourceType>("policy");
  const [publishedDate, setPublishedDate] = useState("");
  const [authorityTier, setAuthorityTier] = useState(2);
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!file) {
      setErrorMsg("Select a .pdf, .md, or .txt file first.");
      return;
    }
    setSubmitting(true);
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      const res = await uploadDocument({
        file,
        title,
        sourceType,
        publishedDate: publishedDate || undefined,
        authorityTier,
      });
      setStatusMsg(
        res.deduplicated
          ? `SHA-256 match: reused existing "${res.document.title}" (${res.document.chunk_count} chunks).`
          : `Indexed "${res.document.title}" (${res.document.chunk_count} chunks).`
      );
      setFile(null);
      setTitle("");
      await onRefresh();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(id: string) {
    setErrorMsg(null);
    try {
      await deleteDocument(id);
      await onRefresh();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
      <div className="flex items-center justify-between">
        <div>
          <span className="font-mono text-xs font-semibold text-indigo-400">
            INGESTION
          </span>
          <h2 className="mt-0.5 text-lg font-semibold text-white">
            Source Corpus &amp; Provenance
          </h2>
        </div>
        <span className="rounded-full border border-slate-700 bg-slate-950 px-2.5 py-0.5 font-mono text-xs text-slate-300">
          {documents.length} docs
        </span>
      </div>

      <form onSubmit={handleSubmit} className="mt-5 space-y-3.5">
        <div>
          <label className="block text-xs font-medium text-slate-300">
            Document File (.pdf, .md, .txt)
          </label>
          <input
            type="file"
            accept=".pdf,.md,.markdown,.txt"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="mt-1 block w-full cursor-pointer rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-300 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-600 file:px-3 file:py-1 file:text-xs file:font-medium file:text-white hover:file:bg-indigo-500"
          />
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-300">
              Title (optional)
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Q4 Cloud Policy"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300">
              Source Type
            </label>
            <select
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value as SourceType)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
            >
              {SOURCE_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-300">
              Published Date
            </label>
            <input
              type="date"
              value={publishedDate}
              onChange={(e) => setPublishedDate(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300">
              Authority Tier (1=Primary, 5=Low)
            </label>
            <input
              type="number"
              min={1}
              max={5}
              value={authorityTier}
              onChange={(e) => setAuthorityTier(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitting ? "Parsing & Embedding (ONNX)..." : "Upload & Index"}
        </button>

        {statusMsg && (
          <p className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
            {statusMsg}
          </p>
        )}
        {errorMsg && (
          <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {errorMsg}
          </p>
        )}
      </form>

      <div className="mt-6 border-t border-slate-800 pt-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Indexed Documents
        </h3>
        {loading ? (
          <p className="mt-3 text-xs text-slate-500">Loading corpus...</p>
        ) : documents.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500">
            No documents indexed yet. Upload two conflicting files to test
            hybrid retrieval.
          </p>
        ) : (
          <ul className="mt-3 space-y-2">
            {documents.map((doc) => (
              <li
                key={doc.id}
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/70 p-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-slate-100">
                    {doc.title}
                  </p>
                  <p className="mt-0.5 font-mono text-[11px] text-slate-400">
                    {doc.source_type} · Tier {doc.authority_tier} ·{" "}
                    {doc.published_date ?? "undated"} · {doc.chunk_count} chunks
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleDelete(doc.id)}
                  className="shrink-0 rounded-md border border-slate-700 px-2 py-1 text-[11px] text-slate-400 hover:border-rose-500/40 hover:text-rose-300"
                >
                  Delete
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
