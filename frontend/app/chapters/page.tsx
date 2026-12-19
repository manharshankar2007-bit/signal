"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { signalApi, type Category, type Overview } from "@/lib/api";

const DESTINATIONS: Record<string, string> = {
  finance: "/finance",
  india: "/finance",
  entrepreneurship: "/entrepreneurship",
  technology: "/technology",
  global_affairs: "/global",
  research: "/research",
  social_intelligence: "/social",
};

export default function ChaptersPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([signalApi.categories(), signalApi.overview()])
      .then(([rows, summary]) => { setCategories(rows); setOverview(summary); })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load the live chapter index."));
  }, []);

  const counts = new Map((overview?.category_distribution ?? []).map((item) => [item.category, item.count]));

  return (
    <div className="mx-auto max-w-5xl">
      <div className="border-b-2 border-[var(--text)] pb-5">
        <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[var(--accent)]">The issue · Section index</div>
        <h1 className="mt-2 text-4xl font-bold sm:text-5xl">Chapters</h1>
        <p className="mt-2 max-w-2xl text-base leading-relaxed text-[var(--muted)]">Explore the reporting by subject. Counts come from the current SIGNAL archive.</p>
      </div>
      {error && <p role="alert" className="mt-5 text-sm text-[var(--bad)]">{error}</p>}
      <div className="mt-6 grid gap-0 sm:grid-cols-2">
        {categories.map((category, index) => {
          const slug = category.slug;
          const href = DESTINATIONS[slug] ?? "/search";
          const count = counts.get(slug) ?? 0;
          return (
            <Link key={category.id} href={href} className="group border-b border-[var(--line)] p-5 transition-colors hover:bg-[var(--bg-elev)] sm:odd:border-r sm:odd:pr-7 sm:even:pl-7">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <div className="font-mono text-[10px] uppercase tracking-[0.18em] text-[var(--accent)]">Chapter {String(index + 1).padStart(2, "0")}</div>
                  <h2 className="mt-2 text-2xl font-semibold group-hover:text-[var(--accent)]">{category.name}</h2>
                  {category.description && <p className="mt-2 max-w-md text-sm leading-relaxed text-[var(--muted)]">{category.description}</p>}
                </div>
                <span className="shrink-0 text-right"><span className="block font-mono text-xl tabular-nums">{count}</span><span className="font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">articles</span></span>
              </div>
              <div className="mt-4 inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-[var(--muted)] group-hover:text-[var(--accent)]">Open chapter <ArrowUpRight size={12} /></div>
            </Link>
          );
        })}
      </div>
      {!categories.length && !error && <p className="py-8 text-sm text-[var(--muted)]">Loading chapter index…</p>}
      <p className="mt-6 font-mono text-[10px] uppercase tracking-wider text-[var(--muted)]">{overview?.total_articles ?? "—"} records across the live archive</p>
    </div>
  );
}
