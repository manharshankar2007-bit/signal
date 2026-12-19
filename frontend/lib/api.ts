const BASE =
  process.env.NEXT_PUBLIC_API_BASE ??
  (typeof window === "undefined" ? "http://127.0.0.1:8000" : "/signal-api");

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const signalApi = {
  health: () => api<Health>("/api/health"),
  overview: () => api<Overview>("/api/overview"),
  articles: (params: Record<string, string | number | undefined> = {}) => {
    const search = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") search.set(k, String(v));
    });
    const q = search.toString();
    return api<ArticleList>(`/api/articles${q ? `?${q}` : ""}`);
  },
  article: (id: string) => api<ArticleDetail>(`/api/articles/${id}`),
  categories: () => api<Category[]>(`/api/categories`),
  briefing: () => api<Briefing>(`/api/briefings/today`),
  social: (person?: string) =>
    api<SocialItem[]>(`/api/social-intelligence${person ? `?person=${encodeURIComponent(person)}` : ""}`),
  trending: () => api<Trending>(`/api/trending`),
  topDevelopments: () => api<TopDevelopments>(`/api/top-developments?limit=20`),
  sources: () => api<Source[]>(`/api/sources`),
  patchSource: (id: string, body: Partial<Source>) =>
    api<Source>(`/api/sources/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  createSource: (body: Partial<Source> & { slug: string; name: string; category: string }) =>
    api<Source>(`/api/sources`, { method: "POST", body: JSON.stringify(body) }),
  collect: (body: object = {}) =>
    api<unknown>(`/api/collect/run`, { method: "POST", body: JSON.stringify(body) }),
  schedulerStatus: () => api<SchedulerStatus>("/api/scheduler/status"),
  collectStatus: () => api<CollectStatus>(`/api/collect/status`),
  search: (q: string, extra: Record<string, string> = {}) => {
    const search = new URLSearchParams({ q, ...extra });
    return api<SearchResult>(`/api/search?${search.toString()}`);
  },
  bookmarks: () => api<ArticleList>(`/api/bookmarks`),
  addBookmark: (article_id: string) =>
    api(`/api/bookmarks`, { method: "POST", body: JSON.stringify({ article_id }) }),
  removeBookmark: (article_id: string) =>
    api(`/api/bookmarks/${article_id}`, { method: "DELETE" }),
  preferences: () => api<Record<string, unknown>>(`/api/preferences`),
  patchPreferences: (body: Record<string, unknown>) =>
    api<Record<string, unknown>>(`/api/preferences`, { method: "PATCH", body: JSON.stringify(body) }),
  people: () => api<Person[]>(`/api/people`),
  addPerson: (body: Person) => api(`/api/people`, { method: "POST", body: JSON.stringify(body) }),
};

export type Summary = {
  short_headline?: string | null;
  concise_summary?: string | null;
  key_facts?: string[] | null;
  main_entities?: string[] | null;
  important_numbers?: string[] | null;
  relevant_dates?: string[] | null;
  what_happened?: string | null;
  why_important?: string | null;
  who_affected?: string | null;
  implications?: string | null;
  watch_next?: string | null;
  facts_vs_analysis?: { confirmed_facts?: string[]; analysis_or_speculation?: string[] } | null;
  model_name?: string | null;
  quality_status?: "pending" | "passed" | "review" | null;
  quality_flags?: string[] | null;
};

export type Article = {
  id: string;
  headline: string;
  url: string;
  source_name: string;
  source_type: string;
  published_at: string | null;
  collected_at: string;
  excerpt: string | null;
  author: string | null;
  country: string | null;
  content_type: string;
  processing_status: string;
  ai_attempts?: number;
  ai_retry_at?: string | null;
  primary_category: string | null;
  tags: string[] | null;
  subcategories: string[] | null;
  importance_score: number | null;
  scoring_explanation: string | null;
  source_credibility: number | null;
  bookmarked: boolean;
  related_story_id?: string | null;
  summary: Summary | null;
};

export type ArticleList = { items: Article[]; total: number; limit?: number; offset?: number };
export type ArticleDetail = Article & {
  related: Article[];
  entities: { id: string; name: string; type: string }[];
  source_meta: { name: string; credibility: number; notes: string | null; homepage_url: string | null; category: string } | null;
};
export type Category = { id: string; slug: string; name: string; parent_slug: string | null; description?: string | null };
export type Briefing = {
  id?: string;
  briefing_date: string;
  title: string | null;
  intro: string | null;
  sections: { category: string; bullets: string[]; article_ids?: string[] }[] | null;
};
export type SocialItem = {
  id: string;
  person_name: string;
  original_post_url: string | null;
  platform: string | null;
  reporting_publication: string;
  reporting_date: string | null;
  topic: string | null;
  summary: string | null;
  context: string | null;
  is_original_social_post: boolean;
  attribution_note: string;
  article_id: string | null;
};
export type Source = {
  id: string;
  slug: string;
  name: string;
  source_type: string;
  category: string;
  homepage_url: string | null;
  feed_url: string | null;
  credibility: number;
  enabled: boolean;
  collection_interval_minutes: number;
  next_collection_at: string | null;
  last_collected_at: string | null;
  last_success_at: string | null;
  consecutive_failures: number;
  last_error: string | null;
  notes: string | null;
};
export type Overview = {
  date: string;
  last_success_at: string | null;
  collected_today: number;
  total_articles: number;
  category_distribution: { category: string; count: number }[];
  important: Article[];
  recent: Article[];
  briefing: Briefing | null;
  mock: boolean;
};
export type Trending = { topics: { topic: string; count: number }[]; stories: { id: string; headline: string; importance_score: number; source_name: string }[] };
export type DevelopmentScorePart = { key: string; label: string; score: number; weight: number; points: number };
export type DevelopmentSource = { name: string; url: string; headline: string; publisher_group: string; published_at: string | null; headline_only: boolean };
export type Development = {
  id: string;
  rank: number;
  headline: string;
  score: number;
  category: string;
  what_happened: string | null;
  why_it_matters: string | null;
  key_facts: string[];
  analysis_or_speculation: string[];
  consequences: string | null;
  watch_next: string | null;
  score_breakdown: DevelopmentScorePart[];
  ranking_explanation: string;
  comparison_to_rank_10?: string;
  independent_sources: number;
  report_count: number;
  evidence_confidence: number;
  user_exception?: boolean;
  sources: DevelopmentSource[];
};
export type TopDevelopments = {
  items: Development[];
  eligible_story_count: number;
  minimum_score: number;
  category_cap: number;
  generated_at: string;
  scoring_weights: Record<string, number>;
};
export type CollectStatus = {
  running: boolean;
  last_run: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  last_result?: unknown;
  last_success_at: string | null;
  recent_logs: { source_slug: string; status: string; items_saved: number; duplicates_skipped: number; error_message: string | null; finished_at: string | null }[];
};
export type SchedulerStatus = {
  running: boolean;
  timezone: string;
  jobs: { id: string; next_run_time: string | null; trigger: string; max_instances: number; coalesce: boolean }[];
  collection: { running: boolean; started_at: string | null; finished_at: string | null; last_run: string | null; last_result: unknown };
  ai: { enabled: false; running: false; paused: true; message: string };
  due_sources: string[];
  sources: { slug: string; name: string; interval_minutes: number; last_success_at: string | null; next_collection_at: string; consecutive_failures: number; last_error: string | null }[];
};
export type Health = { status: string; ai_enabled: false; publication_mode: string; article_count: number; time: string };
export type SearchResult = {
  articles: Article[];
  total: number;
  entities: { id: string; name: string; type: string }[];
  sources: { id: string; name: string; slug: string }[];
  people: { id: string; name: string; organisation: string | null }[];
};
export type Person = {
  id?: string;
  name: string;
  aliases?: string[];
  roles?: string[];
  organisation?: string | null;
  enabled?: boolean;
};
