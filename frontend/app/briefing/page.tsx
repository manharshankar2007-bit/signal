"use client";

import { useCallback, useEffect, useState } from "react";
import { signalApi, type Briefing } from "@/lib/api";

export default function BriefingPage() {
  const [data, setData] = useState<Briefing | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    signalApi.briefing().then(setData).catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
    const refresh = window.setInterval(load, 5 * 60 * 1000);
    return () => window.clearInterval(refresh);
  }, [load]);

  return (
    <div className="mx-auto max-w-3xl">
      <div className="text-[11px] uppercase tracking-[0.18em] text-[var(--accent)]">Daily briefing</div>
      <h1 className="mt-1 text-3xl tracking-tight">{data?.title || "Today"}</h1>
      {error && <p className="mt-3 text-sm text-[var(--bad)]">{error}</p>}
      <p className="mt-4 text-[var(--muted)]">{data?.intro}</p>
      <div className="mt-8 space-y-8">
        {(data?.sections || []).map((section) => (
          <section key={section.category}>
            <h2 className="mb-3 text-sm uppercase tracking-wide text-[var(--accent)]">
              {section.category.replaceAll("_", " ")}
            </h2>
            <ul className="space-y-3">
              {section.bullets.map((b) => (
                <li key={b} className="surface rounded-lg p-4 text-sm leading-relaxed">
                  {b}
                </li>
              ))}
            </ul>
          </section>
        ))}
        {!data?.sections?.length && (
          <p className="text-sm text-[var(--muted)]">
            No current development cleared 80/100. SIGNAL collects on schedule and refreshes this issue without AI.
          </p>
        )}
      </div>
    </div>
  );
}
