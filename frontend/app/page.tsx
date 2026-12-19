"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { signalApi, type Overview, type Trending, type CollectStatus, type SchedulerStatus, type TopDevelopments, type Development } from "@/lib/api";

export default function OverviewPage() {
  const [data, setData] = useState<Overview | null>(null);
  const [trend, setTrend] = useState<Trending | null>(null);
  const [ranking, setRanking] = useState<TopDevelopments | null>(null);
  const [status, setStatus] = useState<CollectStatus | null>(null);
  const [scheduler, setScheduler] = useState<SchedulerStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [overview, trending, topDevelopments, collect, schedulerStatus] = await Promise.all([
        signalApi.overview(),
        signalApi.trending(),
        signalApi.topDevelopments(),
        signalApi.collectStatus(),
        signalApi.schedulerStatus(),
      ]);
      setData(overview);
      setTrend(trending);
      setRanking(topDevelopments);
      setStatus(collect);
      setScheduler(schedulerStatus);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to reach API");
    }
  }, []);

  useEffect(() => {
    void Promise.resolve().then(load).catch(() => undefined);
    const refresh = window.setInterval(() => { void load(); }, 5 * 60 * 1000);
    return () => window.clearInterval(refresh);
  }, [load]);

  return (
    <div className="mx-auto max-w-[1320px] space-y-8">
      <div className="border-b-2 border-[var(--text)] pb-5">
        <div className="flex flex-wrap items-end justify-between gap-5">
          <div>
            <div className="font-mono text-[10px] uppercase tracking-[0.22em] text-[var(--accent)]">Autonomous intelligence · Daily edition</div>
            <h1 className="mt-2 text-5xl font-black tracking-tight sm:text-6xl">The Signal</h1>
            <p className="mt-2 font-serif text-lg italic text-[var(--muted)]">A considered read on what matters.</p>
          </div>
          <div className="pb-1 text-right font-mono text-[10px] uppercase tracking-wider text-[var(--muted)]">
            <div>Issue · {data?.date ?? "Today"}</div>
            <div className="mt-1">{data?.total_articles ?? "—"} stories in today’s edition</div>
          </div>
        </div>
        <div className="mt-5 flex flex-wrap gap-2 border-t border-[var(--line)] pt-4">
          <button
            onClick={async () => {
              await signalApi.collect({});
              await load();
            }}
            className="rounded-md border border-[var(--accent)] px-3 py-1.5 text-sm text-[var(--accent)]"
          >
            Run collection
          </button>
        </div>
      </div>
      {error && (
        <div className="surface rounded-lg p-4 text-sm text-[var(--bad)]">
          Cannot reach the SIGNAL backend at port 8000. Start `uvicorn app.main:app --port 8000` from `/backend`.
        </div>
      )}
      <div className="grid gap-0 border-y border-[var(--line)] sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Collected today · IST" value={String(data?.collected_today ?? 0)} />
        <Stat label="Last successful collection" value={data?.last_success_at ? new Date(data.last_success_at).toLocaleString() : "Never"} />
        <Stat label="Next scheduled source" value={nextSource(scheduler)} />
        <Stat label="Source health alerts" value={String(scheduler?.sources.filter((source) => source.consecutive_failures > 0).length ?? 0)} />
        <Stat label="Current edition · retained stories" value={String(data?.total_articles ?? 0)} />
        <Stat label="Daily storage threshold" value=">80 / 100" />
        <Stat label="Publication method" value="Local rules · no AI" />
      </div>
      <section className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--line)] pb-4">
        <div>
          <h2 className="font-mono text-[10px] uppercase tracking-[0.17em]">Background operations</h2>
          <p className="mt-1 text-xs text-[var(--muted)]">{scheduler?.running ? `Scheduler active · ${scheduler.timezone}` : "Scheduler unavailable"} · daily reset at 00:05 · AI disabled</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => void load()} className="border border-[var(--line)] px-3 py-2 font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">Refresh status</button>
        </div>
      </section>
      {data?.mock && (
        <div className="rounded-md border border-[var(--accent)] px-3 py-2 text-xs text-[var(--accent)]">
          MOCK DATA — labelled placeholder only. Live mode is active once collection has run.
        </div>
      )}
      <section className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="space-y-4">
          <div className="border-b border-[var(--text)] pb-2">
            <h2 className="font-mono text-[11px] uppercase tracking-[0.18em]">Most important developments</h2>
            <p className="mt-1 text-xs text-[var(--muted)]">{ranking?.items.length ?? 0} selected · unique developments · minimum score {ranking?.minimum_score ?? 80}/100</p>
          </div>
          {ranking?.items.map((story) => <DevelopmentCard key={story.id} story={story} />)}
          {ranking && ranking.items.length === 0 && <p className="surface p-5 text-sm text-[var(--muted)]">No current development cleared 80/100 today. The issue refreshes automatically as new reporting arrives.</p>}
        </div>
        <div className="space-y-4 border-l border-[var(--line)] pl-0 lg:pl-5">
          <div className="surface p-4">
            <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Trending topics</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {trend?.topics.map((t) => (
                <li key={t.topic} className="flex justify-between">
                  <span>{t.topic}</span>
                  <span className="score-pill text-[var(--muted)]">{t.count}</span>
                </li>
              ))}
              {!trend?.topics.length && <li className="text-[var(--muted)]">Collect data to see topics.</li>}
            </ul>
          </div>
          <div className="surface p-4">
            <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Category distribution</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {data?.category_distribution.map((row) => (
                <li key={row.category} className="flex justify-between">
                  <span>{row.category}</span>
                  <span className="text-[var(--muted)]">{row.count}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="surface p-4">
            <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Collection health</h2>
            <p className="mt-2 text-sm text-[var(--muted)]">{status?.running ? "Running…" : "Idle"} · next source check {nextSource(scheduler)}</p>
            <ul className="mt-2 space-y-1 text-xs text-[var(--muted)]">
              {status?.recent_logs.slice(0, 6).map((log, i) => (
                <li key={i}>
                  {log.source_slug}: {log.status} · saved {log.items_saved}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
      {data?.briefing && (
        <section className="surface p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg">{data.briefing.title || "Daily briefing"}</h2>
            <Link href="/briefing" className="text-sm text-[var(--accent-2)]">
              Open
            </Link>
          </div>
          <p className="mt-2 text-sm text-[var(--muted)]">{data.briefing.intro}</p>

        </section>
      )}
    </div>
  );
}

function DevelopmentCard({ story }: { story: Development }) {
  return (
    <article className="surface p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 font-mono text-[10px] uppercase tracking-wider text-[var(--muted)]">
        <span className="text-[var(--accent)]">#{story.rank} · {story.category.replaceAll("_", " ")}</span>
        <span>{story.user_exception ? "User-approved retention exception" : `${story.independent_sources} independent sources · ${story.report_count} reports`}</span>
        <span className="score-pill rounded border border-[var(--accent)] px-2 py-1 text-[var(--accent)]">{story.score}/100</span>
      </div>
      <h3 className="mt-3 font-serif text-2xl font-semibold leading-tight sm:text-3xl">{story.headline}</h3>
      {story.what_happened && <p className="mt-3 max-w-4xl text-sm leading-relaxed">{story.what_happened}</p>}
      {story.why_it_matters && <p className="mt-3 max-w-4xl border-l-2 border-[var(--accent)] pl-3 text-sm leading-relaxed"><strong className="text-[var(--accent)]">Why it matters. </strong>{story.why_it_matters}</p>}
      {story.analysis_or_speculation.length > 0 && <details className="mt-3 text-xs text-[var(--muted)]"><summary className="cursor-pointer font-mono uppercase tracking-wider">Editorial analysis (inference)</summary><ul className="mt-2 list-disc space-y-1 pl-5">{story.analysis_or_speculation.map((note, i) => <li key={i}>{note}</li>)}</ul></details>}
      {story.key_facts.length > 0 && <div className="mt-4"><h4 className="font-mono text-[10px] uppercase tracking-wider text-[var(--muted)]">Figures and confirmed facts</h4><ul className="mt-2 list-disc space-y-1 pl-5 text-sm">{story.key_facts.map((fact, i) => <li key={i}>{fact}</li>)}</ul></div>}
      {(story.consequences || story.watch_next) && <div className="mt-4 grid gap-4 sm:grid-cols-2">{story.consequences && <p className="text-sm leading-relaxed"><strong>Potential consequences. </strong>{story.consequences}</p>}{story.watch_next && <p className="text-sm leading-relaxed"><strong>What to watch next. </strong>{story.watch_next}</p>}</div>}
      <details className="mt-4 border-t border-[var(--line)] pt-3">
        <summary className="cursor-pointer font-mono text-[10px] uppercase tracking-wider text-[var(--accent-2)]">Why this rank · evidence confidence {story.evidence_confidence}/100</summary>
        <p className="mt-2 text-xs text-[var(--muted)]">{story.ranking_explanation} {story.rank === 1 && story.comparison_to_rank_10 ? story.comparison_to_rank_10 : ""}</p>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">{story.score_breakdown.map((part) => <li key={part.key} className="flex justify-between gap-2 border-b border-[var(--line)] py-1 text-xs"><span>{part.label} · {Math.round(part.score)} × {Math.round(part.weight * 100)}%</span><strong>{part.points.toFixed(1)}</strong></li>)}</ul>
      </details>
      <div className="mt-4 border-t border-[var(--line)] pt-3">
        <h4 className="font-mono text-[10px] uppercase tracking-wider text-[var(--muted)]">Original reporting</h4>
        <ul className="mt-2 space-y-1">{story.sources.map((source) => <li key={source.url}><a href={source.url} target="_blank" rel="noreferrer" className="text-xs text-[var(--accent-2)] underline">{source.name}: {source.headline}</a>{source.headline_only && <span className="ml-2 text-[10px] text-[var(--muted)]">headline link</span>}</li>)}</ul>
      </div>
    </article>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="surface rounded-lg p-4">
      <div className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{label}</div>
      <div className="mt-1 text-lg">{value}</div>
    </div>
  );
}

function nextSource(scheduler: SchedulerStatus | null) {
  const dates = (scheduler?.sources ?? []).map((source) => source.next_collection_at).filter(Boolean).sort();
  if (!dates.length) return "—";
  const value = dates[0];
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleString(undefined, { timeZone: "Asia/Kolkata", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}
