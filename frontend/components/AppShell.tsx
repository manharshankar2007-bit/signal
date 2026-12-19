"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Bookmark, Briefcase, ChevronDown, Cpu, Database, Globe2, Landmark, Menu, Newspaper, Radio, Search, Settings, Sparkles, X } from "lucide-react";

const PRIMARY_NAV = [
  { href: "/", label: "Cover" },
  { href: "/chapters", label: "Chapters" },
  { href: "/data", label: "Data atlas" },
  { href: "/briefing", label: "Briefings" },
  { href: "/archive", label: "Archive" },
];

const SECTIONS = [
  { href: "/", label: "Today’s cover", note: "Overview", icon: Newspaper },
  { href: "/chapters", label: "Chapters", note: "Explore the live topic feeds", icon: Newspaper },
  { href: "/data", label: "Data atlas", note: "Corpus and topic signals", icon: Database },
  { href: "/briefing", label: "Daily briefing", note: "The essential read", icon: Newspaper },
  { href: "/finance", label: "Finance & markets", note: "Capital and companies", icon: Landmark },
  { href: "/entrepreneurship", label: "Entrepreneurship", note: "Founders and new ventures", icon: Briefcase },
  { href: "/technology", label: "Technology & AI", note: "Systems changing the world", icon: Cpu },
  { href: "/global", label: "Global affairs", note: "Geopolitics and policy", icon: Globe2 },
  { href: "/social", label: "Social intelligence", note: "People and public signals", icon: Radio },
  { href: "/research", label: "Research & deep reads", note: "Longer investigations", icon: Sparkles },
  { href: "/bookmarks", label: "Reading list", note: "Your saved articles", icon: Bookmark },
  { href: "/archive", label: "Archive", note: "Browse collected reporting", icon: Database },
  { href: "/sources", label: "Source directory", note: "Manage the collection", icon: Database },
  { href: "/settings", label: "Settings", note: "Preferences and controls", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [q, setQ] = useState("");
  const [contentsOpen, setContentsOpen] = useState(false);

  useEffect(() => {
    const theme = localStorage.getItem("signal-theme") || "dark";
    document.documentElement.setAttribute("data-theme", theme);
  }, []);

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="sticky top-0 z-30 border-b border-[var(--line)] bg-[var(--bg-elev)]/95 backdrop-blur">
        <div className="mx-auto flex h-[62px] max-w-[1440px] items-center justify-between gap-4 px-4 sm:px-7 lg:px-10">
          <Link href="/" className="shrink-0 font-serif text-[22px] font-black tracking-[-0.04em] sm:text-2xl" aria-label="The Signal home">
            The Signal<span className="text-[var(--accent)]">.</span>
          </Link>

          <nav aria-label="Primary sections" className="hidden items-center gap-5 font-mono text-[10px] uppercase tracking-[0.12em] text-[var(--muted)] lg:flex xl:gap-7">
            {PRIMARY_NAV.map((item) => {
              const active = item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(`${item.href}/`);
              return <Link key={item.href} href={item.href} aria-current={active ? "page" : undefined} className={`whitespace-nowrap py-2 transition-colors hover:text-[var(--accent)] ${active ? "font-bold text-[var(--text)] underline decoration-[var(--accent)] decoration-2 underline-offset-[9px]" : ""}`}>{item.label}</Link>;
            })}
          </nav>

          <form className="hidden min-w-0 max-w-[240px] flex-1 items-center gap-2 border-b border-[var(--line)] pb-1 md:flex lg:max-w-[210px]" onSubmit={(e) => { e.preventDefault(); if (q.trim()) router.push(`/search?q=${encodeURIComponent(q.trim())}`); }}>
            <Search size={14} className="shrink-0 text-[var(--muted)]" aria-hidden="true" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search the archive" aria-label="Search articles, companies, people, and sources" className="w-full bg-transparent font-mono text-[10px] outline-none placeholder:text-[var(--muted)]" />
          </form>

          <button type="button" onClick={() => setContentsOpen((open) => !open)} aria-expanded={contentsOpen} aria-controls="signal-contents" className="inline-flex shrink-0 items-center gap-2 bg-[var(--text)] px-3 py-2 font-mono text-[10px] uppercase tracking-wider text-[var(--bg-elev)] transition-colors hover:bg-[var(--accent)] sm:px-4">
            {contentsOpen ? <X size={14} /> : <Menu size={14} />}
            <span className="hidden sm:inline">Contents</span>
            <ChevronDown size={12} className={`hidden transition-transform sm:block ${contentsOpen ? "rotate-180" : ""}`} />
          </button>
        </div>

        <div className="border-t border-[var(--line)]/70 lg:hidden">
          <nav aria-label="Primary sections" className="mx-auto flex max-w-[1440px] gap-5 overflow-x-auto px-4 py-2 font-mono text-[9px] uppercase tracking-[0.12em] text-[var(--muted)] sm:px-7">
            {PRIMARY_NAV.map((item) => <Link key={item.href} href={item.href} aria-current={pathname === item.href ? "page" : undefined} className={`shrink-0 ${pathname === item.href ? "font-bold text-[var(--accent)]" : ""}`}>{item.label}</Link>)}
          </nav>
        </div>

        {contentsOpen && <div id="signal-contents" className="border-t border-[var(--line)] bg-[var(--bg-elev)] shadow-lg">
          <div className="mx-auto max-w-[1440px] px-4 py-5 sm:px-7 lg:px-10">
            <div className="mb-3 flex items-center justify-between border-b border-[var(--text)] pb-2">
              <h2 className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em]">Sections & tools</h2>
              <Link href="/search" onClick={() => setContentsOpen(false)} className="inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-[var(--accent)] md:hidden"><Search size={12} /> Search</Link>
            </div>
            <nav aria-label="All SIGNAL pages" className="grid gap-x-6 gap-y-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {SECTIONS.map((item) => {
                const Icon = item.icon;
                const active = item.href === "/" ? pathname === "/" : pathname === item.href || pathname.startsWith(`${item.href}/`);
                return <Link key={item.href} href={item.href} onClick={() => setContentsOpen(false)} aria-current={active ? "page" : undefined} className={`group flex items-start gap-3 border-b border-[var(--line)]/70 py-3 hover:text-[var(--accent)] ${active ? "text-[var(--accent)]" : ""}`}><Icon size={15} className="mt-0.5 shrink-0" strokeWidth={1.6} /><span><span className="block text-sm font-semibold leading-tight">{item.label}</span><span className="mt-1 block font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">{item.note}</span></span></Link>;
              })}
              <Link href="/search" onClick={() => setContentsOpen(false)} className="group flex items-start gap-3 border-b border-[var(--line)]/70 py-3 text-[var(--text)] hover:text-[var(--accent)]"><Search size={15} className="mt-0.5 shrink-0" strokeWidth={1.6} /><span><span className="block text-sm font-semibold leading-tight">Search & filters</span><span className="mt-1 block font-mono text-[9px] uppercase tracking-wider text-[var(--muted)]">Find in the archive</span></span></Link>
            </nav>
          </div>
        </div>}
      </header>
      <main className="mx-auto min-h-[calc(100vh-63px)] max-w-[1440px] px-4 py-6 sm:px-7 sm:py-8 lg:px-10">{children}</main>
    </div>
  );
}
