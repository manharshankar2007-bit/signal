"use client";

import { useCallback, useEffect, useState } from "react";
import { signalApi, type Person } from "@/lib/api";

export default function SettingsPage() {
  const [people, setPeople] = useState<Person[]>([]);
  const [name, setName] = useState("");
  const [org, setOrg] = useState("");

  const load = useCallback(async () => {
    setPeople(await signalApi.people());
  }, []);

  useEffect(() => {
    void Promise.resolve().then(load).catch(() => undefined);
  }, [load]);

  function setTheme(theme: string) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("signal-theme", theme);
    void signalApi.patchPreferences({ theme });
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <h1 className="text-2xl tracking-tight">Settings</h1>
      <section className="surface rounded-lg p-4 space-y-3">
        <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Appearance</h2>
        <div className="flex gap-2">
          <button onClick={() => setTheme("dark")} className="rounded border border-[var(--line)] px-3 py-1 text-sm">
            Dark
          </button>
          <button onClick={() => setTheme("light")} className="rounded border border-[var(--line)] px-3 py-1 text-sm">
            Light
          </button>
        </div>
      </section>
      <section className="surface rounded-lg p-4 space-y-3">
        <h2 className="text-sm uppercase tracking-wide text-[var(--muted)]">Influential people</h2>
        <form
          className="flex gap-2"
          onSubmit={async (e) => {
            e.preventDefault();
            await signalApi.addPerson({ name, organisation: org, aliases: [], roles: [], enabled: true });
            setName("");
            setOrg("");
            load();
          }}
        >
          <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" className="flex-1 rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
          <input value={org} onChange={(e) => setOrg(e.target.value)} placeholder="Organisation" className="flex-1 rounded border border-[var(--line)] bg-transparent px-2 py-1 text-sm" />
          <button className="rounded bg-[var(--bg-hover)] px-3 text-sm">Add</button>
        </form>
        <ul className="max-h-64 space-y-1 overflow-auto text-sm">
          {people.map((p) => (
            <li key={p.name} className="flex justify-between border-b border-[var(--line)] py-1">
              <span>{p.name}</span>
              <span className="text-[var(--muted)]">{p.organisation}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
