"use client";

import { use, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Bookmark, ExternalLink } from "lucide-react";
import { signalApi, type ArticleDetail } from "@/lib/api";

export default function ArticlePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [article, setArticle] = useState<ArticleDetail | null>(null);

  const load = useCallback(async () => {
    setArticle(await signalApi.article(id));
  }, [id]);

  useEffect(() => {
    void Promise.resolve().then(load).catch(() => undefined);
  }, [load]);

  if (!article) return <p className="text-sm text-[var(--muted)]">Loading…</p>;
  const s = article.summary;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
        {article.source_name} · {article.primary_category} · {article.author || "No byline"}
      </div>
      <div className="flex items-start justify-between gap-3">
        <h1 className="text-3xl leading-tight tracking-tight">{article.headline}</h1>
        <div className="score-pill rounded border border-[var(--line)] px-2 py-1 text-[var(--accent)]">
          {article.importance_score ?? "—"}
        </div>
      </div>
      <div className="flex gap-3 text-sm">
        <a href={article.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[var(--accent-2)]">
          Original source <ExternalLink size={14} />
        </a>
        <button
          onClick={async () => {
            if (article.bookmarked) await signalApi.removeBookmark(article.id);
            else await signalApi.addBookmark(article.id);
            load();
          }}
          className="inline-flex items-center gap-1 text-[var(--muted)]"
        >
          <Bookmark size={14} fill={article.bookmarked ? "currentColor" : "none"} /> Bookmark
        </button>
      </div>
      {article.source_meta && (
        <div className="surface rounded-lg p-4 text-sm">
          <div className="text-[11px] uppercase tracking-wide text-[var(--muted)]">Source credibility</div>
          <p className="mt-1">
            {article.source_meta.name} · score {article.source_meta.credibility}/100
          </p>
          {article.source_meta.notes && <p className="mt-1 text-[var(--muted)]">{article.source_meta.notes}</p>}
        </div>
      )}
      {s?.concise_summary && (
        <section>
          <h2 className="text-sm uppercase tracking-wide text-[var(--accent)]">Source summary</h2>
          <p className="mt-2 leading-relaxed">{s.concise_summary}</p>
          {s.model_name && <p className="mt-1 text-xs text-[var(--muted)]">Model: {s.model_name}</p>}
        </section>
      )}
      {s?.key_facts && s.key_facts.length > 0 && (
        <section>
          <h2 className="text-sm uppercase tracking-wide text-[var(--accent)]">Key facts</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {s.key_facts.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </section>
      )}
      {(s?.what_happened || s?.why_important) && (
        <section className="grid gap-3">
          {[
            ["What happened", s?.what_happened],
            ["Why it is important", s?.why_important],
            ["Who is affected", s?.who_affected],
            ["Implications", s?.implications],
            ["Watch next", s?.watch_next],
          ].map(([label, value]) =>
            value ? (
              <div key={String(label)} className="surface rounded-lg p-4">
                <div className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{label}</div>
                <p className="mt-1 text-sm leading-relaxed">{value}</p>
              </div>
            ) : null,
          )}
        </section>
      )}
      {s?.facts_vs_analysis && (
        <section className="grid gap-3 md:grid-cols-2">
          <div className="surface rounded-lg p-4">
            <div className="text-[11px] uppercase text-[var(--good)]">Confirmed facts</div>
            <ul className="mt-2 list-disc pl-4 text-sm">
              {(s.facts_vs_analysis.confirmed_facts || []).map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </div>
          <div className="surface rounded-lg p-4">
            <div className="text-[11px] uppercase text-[var(--accent)]">Analysis / speculation</div>
            <ul className="mt-2 list-disc pl-4 text-sm">
              {(s.facts_vs_analysis.analysis_or_speculation || []).map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </div>
        </section>
      )}
      {article.excerpt && (
        <section>
          <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Source excerpt</h2>
          <p className="mt-2 text-sm text-[var(--muted)]">{article.excerpt}</p>
        </section>
      )}
      {article.scoring_explanation && (
        <p className="text-xs text-[var(--muted)]">{article.scoring_explanation}</p>
      )}
      <section>
        <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Entities</h2>
        <div className="mt-2 flex flex-wrap gap-2">
          {article.entities.map((e) => (
            <span key={e.id} className="rounded-full border border-[var(--line)] px-2 py-0.5 text-xs">
              {e.name}
            </span>
          ))}
          {s?.main_entities?.map((e) => (
            <span key={e} className="rounded-full border border-[var(--line)] px-2 py-0.5 text-xs">
              {e}
            </span>
          ))}
        </div>
      </section>
      {article.related?.length > 0 && (
        <section>
          <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Related reporting</h2>
          <ul className="mt-2 space-y-2">
            {article.related.map((r) => (
              <li key={r.id}>
                <Link href={`/articles/${r.id}`} className="text-sm hover:text-[var(--accent)]">
                  {r.headline}
                </Link>
                <span className="ml-2 text-xs text-[var(--muted)]">{r.source_name}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
