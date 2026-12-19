"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArticleCard } from "@/components/ArticleCard";
import { signalApi, type Article, type Source } from "@/lib/api";

export default function ArchivePage() {
  const [items, setItems] = useState<Article[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const [total, setTotal] = useState(0);
  const [sort, setSort] = useState<"latest" | "important">("latest");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [result, sourceRows] = await Promise.all([
        signalApi.articles({ sort, limit: 60 }),
        signalApi.sources(),
      ]);
      setItems(result.items);
      setTotal(result.total);
      setSources(sourceRows);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the live archive.");
    }
  }, [sort]);

  useEffect(() => { void Promise.resolve().then(load); }, [load]);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="border-b-2 border-[var(--text)] pb-5">
        <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[var(--accent)]">The issue · Index</div>
        <h1 className="mt-2 text-4xl font-bold sm:text-5xl">Archive</h1>
        <p className="mt-2 max-w-2xl text-base leading-relaxed text-[var(--muted)]">Collected reporting, indexed from your local SIGNAL database.</p>
      </div>
      <nav aria-label="Archive views" className="flex flex-wrap gap-x-6 gap-y-2 border-b border-[var(--line)] py-3 font-mono text-[10px] uppercase tracking-wider">
        <span aria-current="page" className="font-bold text-[var(--accent)]">Index</span>
        <Link href="/sources" className="text-[var(--muted)] hover:text-[var(--accent)]">Sources ({sources.length || "—"})</Link>
        <Link href="/bookmarks" className="text-[var(--muted)] hover:text-[var(--accent)]">Saved articles</Link>
        <a href="#methodology" className="text-[var(--muted)] hover:text-[var(--accent)]">Methodology</a>
      </nav>
      <div className="flex flex-wrap items-end justify-between gap-4 py-5">
        <div><div className="font-serif text-3xl tabular-nums">{total || "—"}</div><div className="font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">records · {sources.length || "—"} sources</div></div>
        <div className="flex gap-2 font-mono text-[10px] uppercase tracking-wider">
          {(["latest", "important"] as const).map((mode) => <button key={mode} type="button" onClick={() => setSort(mode)} aria-pressed={sort === mode} className={`border px-3 py-2 ${sort === mode ? "border-[var(--accent)] text-[var(--accent)]" : "border-[var(--line)] text-[var(--muted)]"}`}>{mode === "latest" ? "Latest" : "Most important"}</button>)}
        </div>
      </div>
      {error && <p role="alert" className="mb-4 text-sm text-[var(--bad)]">{error}</p>}
      <div className="grid gap-3">{items.map((article) => <ArticleCard key={article.id} article={article} onChange={load} />)}</div>
      {!items.length && !error && <p className="py-8 text-sm text-[var(--muted)]">Loading archive…</p>}
      {items.length > 0 && <p className="mt-4 font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">Showing {items.length} most {sort === "latest" ? "recent" : "important"} records of {total}</p>}
      <section id="methodology" className="mt-10 border-t-2 border-[var(--text)] pt-4">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.18em]">Methodology & provenance</h2>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-[var(--muted)]">Articles are collected from the enabled sources listed in the source directory. Summaries and classifications are produced by the configured local model when source text supports analysis. Importance combines event significance, personal relevance, source credibility, corroboration, and recency. Open an article to inspect its source and analysis details.</p>
        <Link href="/sources" className="mt-3 inline-block font-mono text-[10px] uppercase tracking-wider text-[var(--accent)]">Review the source directory →</Link>
      </section>
    </div>
  );
}
