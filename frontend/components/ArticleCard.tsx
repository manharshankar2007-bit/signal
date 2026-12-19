"use client";

import Link from "next/link";
import { Bookmark, ExternalLink } from "lucide-react";
import type { Article } from "@/lib/api";
import { signalApi } from "@/lib/api";
import { useState } from "react";

function formatTime(value: string | null) {
  if (!value) return "Unknown date";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "Unknown date";
  return d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function ArticleCard({ article, onChange }: { article: Article; onChange?: () => void }) {
  const [busy, setBusy] = useState(false);
  const why = article.summary?.why_important;
  const summary = article.summary?.concise_summary || article.excerpt;

  async function toggleBookmark() {
    setBusy(true);
    try {
      if (article.bookmarked) await signalApi.removeBookmark(article.id);
      else await signalApi.addBookmark(article.id);
      onChange?.();
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="surface p-5 sm:p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="mb-3 flex flex-wrap items-center gap-2 font-mono text-[10px] uppercase tracking-[0.12em] text-[var(--muted)]">
            <span className="font-semibold text-[var(--accent)]">{article.source_name}</span>
            <span>·</span>
            <span>{formatTime(article.published_at || article.collected_at)}</span>
            {article.primary_category && (
              <>
                <span>·</span>
                <span>{article.primary_category.replaceAll("_", " ")}</span>
              </>
            )}
          </div>
          <Link href={`/articles/${article.id}`} className="font-serif text-xl font-semibold leading-tight hover:text-[var(--accent)] sm:text-2xl">
            {article.headline}
          </Link>
        </div>
        <div className="flex items-center gap-2">
          <div className="score-pill rounded border border-[var(--line)] px-2 py-1 text-xs text-[var(--accent)]">
            {article.importance_score ?? "—"}
          </div>
          <button disabled={busy} onClick={toggleBookmark} className="text-[var(--muted)] hover:text-[var(--accent)]" aria-label="Bookmark">
            <Bookmark size={16} fill={article.bookmarked ? "currentColor" : "none"} />
          </button>
        </div>
      </div>
      {summary && <p className="mt-3 max-w-4xl font-serif text-base leading-relaxed text-[var(--muted)]">{summary}</p>}
      {why && (
        <p className="mt-3 max-w-4xl border-l-2 border-[var(--accent)] pl-3 text-sm leading-relaxed">
          <span className="font-semibold text-[var(--accent)]">Why it matters. </span>
          {why}
        </p>
      )}
      <div className="mt-5 flex items-center gap-4 border-t border-[var(--line)] pt-3 font-mono text-[10px] uppercase tracking-wider">
        <a href={article.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[var(--accent-2)]">
          Original source <ExternalLink size={12} />
        </a>
        <Link href={`/articles/${article.id}`} className="text-[var(--muted)]">
          Details
        </Link>
      </div>
    </article>
  );
}
