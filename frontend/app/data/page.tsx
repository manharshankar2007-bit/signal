"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { signalApi, type Overview, type Trending } from "@/lib/api";

export default function DataAtlasPage() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [trending, setTrending] = useState<Trending | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([signalApi.overview(), signalApi.trending()])
      .then(([summary, topics]) => { setOverview(summary); setTrending(topics); })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load live corpus data."));
  }, []);

  const maxCount = Math.max(1, ...(overview?.category_distribution ?? []).map((row) => row.count));
  const categories = [...(overview?.category_distribution ?? [])].sort((a, b) => b.count - a.count);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="border-b-2 border-[var(--text)] pb-5">
        <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[var(--accent)]">The issue · Evidence & distribution</div>
        <h1 className="mt-2 text-4xl font-bold sm:text-5xl">Data atlas</h1>
        <p className="mt-2 max-w-2xl text-base leading-relaxed text-[var(--muted)]">A live map of the collected corpus and recurring topics. These figures are computed from SIGNAL’s local database.</p>
      </div>
      {error && <p role="alert" className="mt-5 text-sm text-[var(--bad)]">{error}</p>}
      <div className="mt-6 grid border-y border-[var(--line)] sm:grid-cols-3">
        <Metric label="Articles in archive" value={overview?.total_articles} />
        <Metric label="Collected today" value={overview?.collected_today} />
        <Metric label="Topics tracked" value={trending?.topics.length} />
      </div>
      <div className="mt-8 grid gap-8 lg:grid-cols-[1.2fr_0.8fr]">
        <section>
          <h2 className="mb-3 border-b border-[var(--text)] pb-2 font-mono text-[10px] uppercase tracking-[0.17em]">Archive by category</h2>
          <div className="space-y-4">
            {categories.map((row) => (
              <Link href="/chapters" key={row.category} className="group grid grid-cols-[minmax(110px,170px)_1fr_42px] items-center gap-3 text-sm">
                <span className="capitalize group-hover:text-[var(--accent)]">{row.category.replaceAll("_", " ")}</span>
                <span className="h-2 bg-[var(--bg-hover)]"><span className="block h-full bg-[var(--accent)]" style={{ width: `${Math.max(2, (row.count / maxCount) * 100)}%` }} /></span>
                <span className="text-right font-mono text-xs tabular-nums text-[var(--muted)]">{row.count}</span>
              </Link>
            ))}
            {!categories.length && !error && <p className="text-sm text-[var(--muted)]">Loading category data…</p>}
          </div>
        </section>
        <section>
          <h2 className="mb-3 border-b border-[var(--text)] pb-2 font-mono text-[10px] uppercase tracking-[0.17em]">Most recurring tags</h2>
          <ol className="divide-y divide-[var(--line)]">
            {(trending?.topics ?? []).slice(0, 12).map((item, index) => (
              <li key={item.topic} className="flex items-baseline justify-between gap-4 py-2.5">
                <Link href={`/search?q=${encodeURIComponent(item.topic)}`} className="font-serif text-base hover:text-[var(--accent)]"><span className="mr-2 font-mono text-[10px] text-[var(--muted)]">{String(index + 1).padStart(2, "0")}</span>{item.topic}</Link>
                <span className="font-mono text-xs tabular-nums text-[var(--muted)]">{item.count}</span>
              </li>
            ))}
          </ol>
          {!trending?.topics.length && !error && <p className="text-sm text-[var(--muted)]">Topic signals will appear as articles are analyzed.</p>}
          <Link href="/archive" className="mt-4 inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-[var(--accent)]">Open archive <ArrowUpRight size={12} /></Link>
        </section>
      </div>
      <p className="mt-8 border-t border-[var(--line)] pt-3 font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">Updated from local records · {overview?.date ?? "Waiting for API"}</p>
    </div>
  );
}

function Metric({ label, value }: { label: string; value?: number }) {
  return <div className="border-b border-[var(--line)] py-4 sm:border-b-0 sm:py-5 sm:not-last:border-r sm:not-last:pr-4 sm:not-first:pl-4"><div className="font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">{label}</div><div className="mt-1 font-serif text-3xl tabular-nums">{value ?? "—"}</div></div>;
}
