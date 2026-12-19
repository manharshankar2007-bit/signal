"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { signalApi, type Person, type SocialItem } from "@/lib/api";

export default function SocialPage() {
  const [items, setItems] = useState<SocialItem[]>([]);
  const [people, setPeople] = useState<Person[]>([]);
  const [person, setPerson] = useState("");

  useEffect(() => {
    signalApi.people().then(setPeople).catch(() => undefined);
  }, []);

  useEffect(() => {
    signalApi.social(person || undefined).then(setItems).catch(() => undefined);
  }, [person]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl tracking-tight">Social Intelligence</h1>
        <p className="mt-1 max-w-2xl text-sm text-[var(--muted)]">
          SIGNAL does not use the X API and does not scrape social networks. These rows are statements and people
          mentioned in curated publications. Original post links appear only when a citation is present in the reporting.
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <button onClick={() => setPerson("")} className={`rounded-full px-3 py-1 text-xs ${!person ? "bg-[var(--bg-hover)]" : "text-[var(--muted)]"}`}>
          All people
        </button>
        {people.map((p) => (
          <button
            key={p.name}
            onClick={() => setPerson(p.name)}
            className={`rounded-full px-3 py-1 text-xs ${person === p.name ? "bg-[var(--bg-hover)]" : "text-[var(--muted)]"}`}
          >
            {p.name}
          </button>
        ))}
      </div>
      <div className="grid gap-3">
        {items.map((item) => (
          <article key={item.id} className="surface rounded-lg p-4">
            <div className="text-[11px] uppercase tracking-wide text-[var(--accent)]">{item.person_name}</div>
            <h2 className="mt-1 text-[15px]">{item.context}</h2>
            {item.summary && <p className="mt-2 text-sm text-[var(--muted)]">{item.summary}</p>}
            <div className="mt-3 flex flex-wrap gap-3 text-xs text-[var(--muted)]">
              <span>Reported by {item.reporting_publication}</span>
              <span>{item.platform}</span>
              <span>{item.is_original_social_post ? "Cited original post" : "Editorial mention"}</span>
              {item.original_post_url && (
                <a href={item.original_post_url} className="text-[var(--accent-2)]" target="_blank" rel="noreferrer">
                  Original post
                </a>
              )}
              {item.article_id && (
                <Link href={`/articles/${item.article_id}`} className="text-[var(--accent-2)]">
                  Reporting article
                </Link>
              )}
            </div>
            <p className="mt-2 text-xs text-[var(--muted)]">{item.attribution_note}</p>
          </article>
        ))}
        {items.length === 0 && (
          <p className="text-sm text-[var(--muted)]">No matches yet. Collect articles, then people on the watchlist are tagged automatically.</p>
        )}
      </div>
    </div>
  );
}
