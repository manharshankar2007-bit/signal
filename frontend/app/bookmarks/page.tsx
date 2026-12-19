"use client";

import { useCallback, useEffect, useState } from "react";
import { ArticleCard } from "@/components/ArticleCard";
import { signalApi, type Article } from "@/lib/api";

export default function BookmarksPage() {
  const [items, setItems] = useState<Article[]>([]);

  const load = useCallback(async () => {
    const data = await signalApi.bookmarks();
    setItems(data.items);
  }, []);

  useEffect(() => {
    void Promise.resolve().then(load).catch(() => undefined);
  }, [load]);

  return (
    <div>
      <h1 className="mb-4 text-2xl tracking-tight">Bookmarks</h1>
      <div className="grid gap-3">
        {items.map((article) => (
          <ArticleCard key={article.id} article={article} onChange={load} />
        ))}
        {items.length === 0 && <p className="text-sm text-[var(--muted)]">No bookmarks yet.</p>}
      </div>
    </div>
  );
}
