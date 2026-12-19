"use client";

import { useCallback, useEffect, useState } from "react";
import { ArticleCard } from "@/components/ArticleCard";
import { signalApi, type Article } from "@/lib/api";

const SORTS = [
  { id: "latest", label: "Latest" },
  { id: "important", label: "Most important" },
  { id: "relevant", label: "Most relevant" },
];

export function ArticleFeed({
  category,
  title,
  subcategories,
}: {
  category?: string | string[];
  title: string;
  subcategories?: string[];
}) {
  const [items, setItems] = useState<Article[]>([]);
  const [sort, setSort] = useState("latest");
  const [sub, setSub] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [minImportance, setMinImportance] = useState(0);

  const load = useCallback(async () => {
    try {
      const cats = Array.isArray(category) ? category : category ? [category] : [undefined];
      const lists = await Promise.all(
        cats.map((c) =>
          signalApi.articles({
            category: c,
            sort,
            min_importance: minImportance || undefined,
            limit: 100,
          }),
        ),
      );
      const merged = new Map<string, Article>();
      lists.flatMap((d) => d.items).forEach((item) => merged.set(item.id, item));
      const values = [...merged.values()];
      setItems(sub ? values.filter((item) => (item.subcategories || []).includes(sub)) : values);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load");
    }
  }, [category, sort, minImportance, sub]);

  useEffect(() => {
    void Promise.resolve().then(load);
    const refresh = window.setInterval(() => { void load(); }, 5 * 60 * 1000);
    return () => window.clearInterval(refresh);
  }, [load]);

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl tracking-tight">{title}</h1>
          <p className="text-sm text-[var(--muted)]">Today’s developments scoring above 80. This edition refreshes daily without AI.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          {SORTS.map((s) => (
            <button
              key={s.id}
              onClick={() => setSort(s.id)}
              className={`rounded-full border px-3 py-1 ${sort === s.id ? "border-[var(--accent)] text-[var(--accent)]" : "border-[var(--line)] text-[var(--muted)]"}`}
            >
              {s.label}
            </button>
          ))}
          <label className="ml-2 text-[var(--muted)]">
            Score ≥
            <input
              type="number"
              min={0}
              max={100}
              value={minImportance}
              onChange={(e) => setMinImportance(Number(e.target.value))}
              className="ml-1 w-16 rounded border border-[var(--line)] bg-transparent px-1 py-0.5"
            />
          </label>
        </div>
      </div>
      {subcategories && (
        <div className="mb-4 flex flex-wrap gap-2">
          <button onClick={() => setSub("")} className={`rounded-full px-3 py-1 text-xs ${!sub ? "bg-[var(--bg-hover)]" : "text-[var(--muted)]"}`}>
            All
          </button>
          {subcategories.map((name) => (
            <button
              key={name}
              onClick={() => setSub(name)}
              className={`rounded-full px-3 py-1 text-xs ${sub === name ? "bg-[var(--bg-hover)]" : "text-[var(--muted)]"}`}
            >
              {name}
            </button>
          ))}
        </div>
      )}
      {error && <p className="mb-3 text-sm text-[var(--bad)]">Backend unavailable. Start FastAPI on port 8000. {error}</p>}
      <div className="grid gap-3">
        {items.map((article) => (
          <ArticleCard key={article.id} article={article} onChange={load} />
        ))}
        {items.length === 0 && !error && (
          <div className="surface rounded-lg p-8 text-sm text-[var(--muted)]">
            No current development cleared 80/100 in this section today. Collection continues automatically.
          </div>
        )}
      </div>
    </div>
  );
}
