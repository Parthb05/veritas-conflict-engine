"use client";

import { useEffect, useState } from "react";

interface HealthPayload {
  status: "ok" | "degraded";
  version: string;
  database: {
    connected: boolean;
    pgvector_enabled: boolean;
    pgvector_version: string | null;
    latency_ms: number;
  };
}

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export function SystemHealthBadge() {
  const [health, setHealth] = useState<HealthPayload | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/api/v1/health`)
      .then(async (res) => {
        const data = (await res.json()) as HealthPayload;
        if (active) {
          setHealth(data);
          setOffline(false);
        }
      })
      .catch(() => {
        if (active) {
          setOffline(true);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  if (offline) {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-300">
        <span className="h-2 w-2 rounded-full bg-amber-400" />
        API Offline ({API_BASE})
      </span>
    );
  }

  if (!health) {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs text-slate-400">
        Checking infrastructure...
      </span>
    );
  }

  const isOk = health.status === "ok" && health.database.pgvector_enabled;

  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${
        isOk
          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
          : "border-rose-500/30 bg-rose-500/10 text-rose-300"
      }`}
    >
      <span
        className={`h-2 w-2 rounded-full ${
          isOk ? "bg-emerald-400" : "bg-rose-400"
        }`}
      />
      {isOk
        ? `API v${health.version} · pgvector ${health.database.pgvector_version} (${health.database.latency_ms}ms)`
        : "Database Degraded"}
    </span>
  );
}
