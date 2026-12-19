"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { ArticleCard } from "@/components/ArticleCard";
import { signalApi, type Article, type SearchResult } from "@/lib/api";

function SearchInner() {
  const params = useSearchParams();
  const initial = params.get("q") || "";
  const [q, setQ] = useState(initial);
  const [category, setCategory] = useState("");
  const [source, setSource] = useState("");
  const [minImportance, setMinImportance] = useState("");
  const [country, setCountry] = useState("");
  const [contentType, setContentType] = useState("");
  const [sort, setSort] = useState("latest");
  const [result, setResult] = useState<SearchResult | null>(null);
  const [items, setItems] = useState<Article[]>([]);

  const run = useCallback(async () => {
    if (q.trim()) {
      const data = await signalApi.search(q.trim(), {
        category,
        source,
        min_importance: minImportance,
        country,
        content_type: contentType,
        sort,
      });
      setResult(data);
      setItems(data.articles);
    } else {
      const data = await signalApi.articles({
        category: category || undefined,
        source: source || undefined,
        min_importance: minImportance || undefined,
        country: country || undefined,
        content_type: contentType || undefined,
        sort,
      });
      setItems(data.items);
      setResult(null);
    }
  }, [q, category, source, minImportance, country, contentType, sort]);

  useEffect(() => {
    void Promise.resolve().then(run).catch(() => undefined);
  }, [run]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl tracking-tight">Search & filters</h1>
      <div className="surface grid gap-2 rounded-lg p-4 md:grid-cols-3">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Query" className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Category" className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input value={source} onChange={(e) => setSource(e.target.value)} placeholder="Source" className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input value={minImportance} onChange={(e) => setMinImportance(e.target.value)} placeholder="Min importance" className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input value={country} onChange={(e) => setCountry(e.target.value)} placeholder="Country (US, IN…)" className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input value={contentType} onChange={(e) => setContentType(e.target.value)} placeholder="Content type" className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <select value={sort} onChange={(e) => setSort(e.target.value)} className="rounded border border-[var(--line)] bg-[var(--card)] px-2 py-1 text-sm">
          <option value="latest">Latest</option>
          <option value="important">Most important</option>
          <option value="relevant">Most relevant</option>
        </select>
        <button onClick={() => run()} className="rounded bg-[var(--bg-hover)] px-3 py-1 text-sm">
          Apply
        </button>
      </div>
      {result && (
        <div className="grid gap-3 md:grid-cols-3 text-sm">
          <Box title="People" items={result.people.map((p) => p.name)} />
          <Box title="Entities" items={result.entities.map((e) => e.name)} />
          <Box title="Sources" items={result.sources.map((s) => s.name)} />
        </div>
      )}
      <div className="grid gap-3">
        {items.map((article) => (
          <ArticleCard key={article.id} article={article} onChange={run} />
        ))}
      </div>
    </div>
  );
}

function Box({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="surface rounded-lg p-3">
      <div className="text-[11px] uppercase text-[var(--muted)]">{title}</div>
      <div className="mt-1 text-[var(--muted)]">{items.length ? items.join(", ") : "None"}</div>
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<p className="text-sm text-[var(--muted)]">Loading search…</p>}>
      <SearchInner />
    </Suspense>
  );
}
