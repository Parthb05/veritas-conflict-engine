export type SourceType = "policy" | "report" | "filing" | "memo" | "other";

export interface DocumentSummary {
  id: string;
  title: string;
  filename: string;
  source_type: SourceType;
  published_date: string | null;
  authority_tier: number;
  file_hash: string;
  chunk_count: number;
  status: string;
  created_at: string;
}

export interface DocumentUploadResponse {
  deduplicated: boolean;
  document: DocumentSummary;
}

export interface SearchHit {
  chunk_id: string;
  document_id: string;
  document_title: string;
  filename: string;
  source_type: string;
  published_date: string | null;
  authority_tier: number;
  chunk_index: number;
  page_num: number | null;
  section_heading: string | null;
  content: string;
  vector_rank: number | null;
  lexical_rank: number | null;
  vector_similarity: number | null;
  lexical_score: number | null;
  rrf_score: number;
}

export interface HybridSearchResponse {
  query: string;
  rrf_k: number;
  latency_ms: number;
  total_hits: number;
  results: SearchHit[];
}

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function listDocuments(): Promise<DocumentSummary[]> {
  const res = await fetch(`${API_BASE}/api/v1/documents`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch documents (${res.status})`);
  }
  return (await res.json()) as DocumentSummary[];
}

export async function uploadDocument(params: {
  file: File;
  title?: string;
  sourceType: SourceType;
  publishedDate?: string;
  authorityTier: number;
}): Promise<DocumentUploadResponse> {
  const form = new FormData();
  form.append("file", params.file);
  if (params.title && params.title.trim()) {
    form.append("title", params.title.trim());
  }
  form.append("source_type", params.sourceType);
  if (params.publishedDate) {
    form.append("published_date", params.publishedDate);
  }
  form.append("authority_tier", String(params.authorityTier));

  const res = await fetch(`${API_BASE}/api/v1/documents`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = (await res.json().catch(() => ({}))) as { detail?: string };
    throw new Error(err.detail ?? `Upload failed (${res.status})`);
  }
  return (await res.json()) as DocumentUploadResponse;
}

export async function deleteDocument(documentId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/documents/${documentId}`, {
    method: "DELETE",
  });
  if (!res.ok && res.status !== 204) {
    throw new Error(`Delete failed (${res.status})`);
  }
}

export async function searchHybrid(params: {
  query: string;
  topK: number;
}): Promise<HybridSearchResponse> {
  const res = await fetch(`${API_BASE}/api/v1/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: params.query, top_k: params.topK }),
  });
  if (!res.ok) {
    const err = (await res.json().catch(() => ({}))) as { detail?: string };
    throw new Error(err.detail ?? `Search failed (${res.status})`);
  }
  return (await res.json()) as HybridSearchResponse;
}
