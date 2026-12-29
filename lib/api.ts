function resolveApiUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (configured === undefined) {
    return typeof window === "undefined" ? "http://localhost:8000" : "";
  }
  const trimmed = configured.trim();
  if (trimmed === "" || trimmed === "/") {
    return "";
  }
  return trimmed.replace(/\/$/, "");
}

export const API_URL = resolveApiUrl();

export interface Publication {
  title: string;
  authors: string;
  venue: string;
  year: number | null;
  citations: number;
  url: string | null;
}

export interface CountItem {
  label: string;
  count: number;
}

export interface LibraryStats {
  author_count: number;
  publication_count: number;
}

export interface AuthStatus {
  configured: boolean;
  unlocked: boolean;
}

export interface AuthorSummary {
  id: number;
  scholar_id: string;
  name: string;
  affiliation: string | null;
  photo_url: string | null;
  citations: number | null;
  h_index: number | null;
  i10_index: number | null;
  source: "live" | "html";
  imported_at: string;
}

export interface AuthorDetail extends AuthorSummary {
  email_domain: string | null;
  photo_url: string | null;
  interests: string[];
  citations_recent: number | null;
  h_index_recent: number | null;
  i10_index: number | null;
  i10_index_recent: number | null;
  truncated: boolean;
  publications: Publication[];
  analytics: {
    publication_count: number;
    listed_citations: number;
    mean_citations: number;
    median_citations: number;
    uncited_count: number;
    computed_h_index: number;
    computed_i10_index: number;
    publications_per_year: CountItem[];
    citations_per_year: CountItem[];
    top_venues: CountItem[];
    top_coauthors: CountItem[];
  };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { credentials: "same-origin", ...init });
  } catch {
    const target = API_URL || "the app API";
    throw new Error(`Cannot reach ${target}. Is the backend running?`);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new Error(detail ?? `Request failed (HTTP ${response.status}).`);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const canRefresh = (author: AuthorSummary) => !author.scholar_id.startsWith("local-");

export const api = {
  authStatus: () => request<AuthStatus>("/api/auth/status"),
  unlock: (password: string) => post<AuthStatus>("/api/auth/unlock", { password }),
  lock: () => request<AuthStatus>("/api/auth/lock", { method: "POST" }),
  listAuthors: () => request<AuthorSummary[]>("/api/authors"),
  libraryStats: () => request<LibraryStats>("/api/authors/stats"),
  getAuthor: (id: string) => request<AuthorDetail>(`/api/authors/${encodeURIComponent(id)}`),
  refreshAuthor: (id: number) => request<AuthorDetail>(`/api/authors/${id}/refresh`, { method: "POST" }),
  deleteAuthor: (id: number) => request<void>(`/api/authors/${id}`, { method: "DELETE" }),
  importProfile: (profile: string) => post<AuthorDetail>("/api/authors/import", { profile }),
  importFromHtml: (html: string, profile?: string) =>
    post<AuthorDetail>("/api/authors/import-html", { html, profile: profile || null }),
  exportUrl: (id: number) => `${API_URL}/api/authors/${id}/export.csv`,
};
