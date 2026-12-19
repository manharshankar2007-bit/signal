"use client";

import { useCallback, useEffect, useState } from "react";
import { signalApi, type Source } from "@/lib/api";

export default function SourcesPage() {
  const [sources, setSources] = useState<Source[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [form, setForm] = useState({ slug: "", name: "", category: "technology", feed_url: "", source_type: "rss", collection_interval_minutes: 60 });

  const load = useCallback(async () => {
    setSources(await signalApi.sources());
  }, []);

  useEffect(() => {
    void Promise.resolve().then(load).catch(() => undefined);
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl tracking-tight">Source Manager</h1>
          <p className="text-sm text-[var(--muted)]">Enable only public feeds. Failed collections stay visible.</p>
        </div>
        <button
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            setMessage("Collecting… this can take a few minutes.");
            try {
              await signalApi.collect({});
              setMessage("Collection finished.");
              await load();
            } catch (err) {
              setMessage(err instanceof Error ? err.message : "Collection failed");
            } finally {
              setBusy(false);
            }
          }}
          className="rounded-md border border-[var(--accent)] px-3 py-1.5 text-sm text-[var(--accent)]"
        >
          {busy ? "Running…" : "Run collection now"}
        </button>
      </div>
      {message && <p className="text-sm text-[var(--muted)]">{message}</p>}
      <form
        className="surface grid gap-2 p-4 md:grid-cols-6"
        onSubmit={async (e) => {
          e.preventDefault();
          await signalApi.createSource(form);
          setForm({ slug: "", name: "", category: "technology", feed_url: "", source_type: "rss", collection_interval_minutes: 60 });
          load();
        }}
      >
        <input required placeholder="slug" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input required placeholder="name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input placeholder="feed url" value={form.feed_url} onChange={(e) => setForm({ ...form, feed_url: e.target.value })} className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <input placeholder="category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
        <label className="flex items-center gap-2 text-xs text-[var(--muted)]">Every <input type="number" min={15} max={1440} value={form.collection_interval_minutes} onChange={(e) => setForm({ ...form, collection_interval_minutes: Number(e.target.value) })} className="w-20 rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm text-[var(--text)]" /> min</label>
        <button className="rounded bg-[var(--bg-hover)] px-2 py-1 text-sm">Add source</button>
      </form>
      <div className="overflow-x-auto surface rounded-lg">
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wide text-[var(--muted)]">
            <tr>
              <th className="px-3 py-2">Source</th>
              <th className="px-3 py-2">Type</th>
              <th className="px-3 py-2">Category</th>
              <th className="px-3 py-2">Last success</th>
              <th className="px-3 py-2">Interval / next check</th>
              <th className="px-3 py-2">Health</th>
              <th className="px-3 py-2">Enabled</th>
            </tr>
          </thead>
          <tbody>
            {sources.map((s) => (
              <tr key={s.id} className="border-t border-[var(--line)]">
                <td className="px-3 py-2">
                  <div>{s.name}</div>
                  <div className="text-xs text-[var(--muted)]">{s.feed_url || "no feed"}</div>
                </td>
                <td className="px-3 py-2">{s.source_type}</td>
                <td className="px-3 py-2">{s.category}</td>
                <td className="px-3 py-2 text-xs">{s.last_success_at ? new Date(s.last_success_at).toLocaleString() : "—"}</td>
                <td className="px-3 py-2 text-xs">
                  <input type="number" min={15} max={1440} defaultValue={s.collection_interval_minutes} aria-label={`${s.name} collection interval in minutes`} className="w-16 border-b border-[var(--line)] bg-transparent px-1 py-0.5" onBlur={async (e) => { const value = Number(e.currentTarget.value); if (value >= 15 && value <= 1440 && value !== s.collection_interval_minutes) { await signalApi.patchSource(s.id, { collection_interval_minutes: value }); await load(); } }} /> min
                  <div className="mt-1 text-[10px] text-[var(--muted)]">Next: {s.next_collection_at ? new Date(s.next_collection_at).toLocaleString(undefined, { timeZone: "Asia/Kolkata", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "Due now"}</div>
                </td>
                <td className="px-3 py-2 text-xs">
                  {!s.last_collected_at ? (
                    <span className="text-[var(--muted)]">Not checked</span>
                  ) : s.consecutive_failures > 0 ? (
                    <span className="text-[var(--bad)]">
                      {s.consecutive_failures} fail{s.consecutive_failures === 1 ? "" : "s"}{s.consecutive_failures >= 3 ? " · alert" : ""}{s.last_error ? ` · ${s.last_error.slice(0, 80)}` : ""}
                    </span>
                  ) : (
                    <span className="text-[var(--good)]">Healthy</span>
                  )}
                </td>
                <td className="px-3 py-2">
                  <button
                    onClick={async () => {
                      await signalApi.patchSource(s.id, { enabled: !s.enabled });
                      load();
                    }}
                    className="text-xs text-[var(--accent-2)]"
                  >
                    {s.enabled ? "Disable" : "Enable"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
