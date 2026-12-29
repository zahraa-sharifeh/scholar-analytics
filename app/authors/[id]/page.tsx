"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AuthorAvatar } from "@/components/AuthorAvatar";
import { ColumnChart, RankedBars } from "@/components/BarChart";
import { ClientDateTime } from "@/components/ClientDateTime";
import { ResearchInsights, SpotlightPublication } from "@/components/ResearchInsights";
import { PublicationsTable } from "@/components/PublicationsTable";
import { api, canRefresh, type AuthStatus, type AuthorDetail } from "@/lib/api";
import { formatCount } from "@/lib/format";
import { scholarProfileUrl } from "@/lib/samples";

function Stat({
  label,
  value,
  note,
  tone = "primary",
}: {
  label: string;
  value: number | null;
  note?: string;
  tone?: "primary" | "sage" | "copper";
}) {
  const display =
    value === null || value === undefined
      ? "—"
      : Number.isInteger(value)
        ? formatCount(value)
        : value.toLocaleString("en-US", { maximumFractionDigits: 1 });
  const toneClass =
    tone === "sage" ? "stat stat-tone-sage" : tone === "copper" ? "stat stat-tone-copper" : "stat";
  return (
    <div className={toneClass}>
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{display}</strong>
      <span className="stat-note">{note ?? "\u00a0"}</span>
    </div>
  );
}

function scholarRecent(value: number | null): string | undefined {
  if (value === null) return undefined;
  return `${formatCount(value)} recent (5 yr)`;
}

export default function AuthorPage() {
  const { id } = useParams<{ id: string }>();
  const [author, setAuthor] = useState<AuthorDetail | null>(null);
  const [auth, setAuth] = useState<AuthStatus | null>(null);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    api
      .getAuthor(id)
      .then(setAuthor)
      .catch((e: Error) => setError(e.message));
    api.authStatus().then(setAuth).catch(() => setAuth({ configured: false, unlocked: false }));
  }, [id]);

  async function refresh(authorId: number) {
    setRefreshing(true);
    setError("");
    try {
      setAuthor(await api.refreshAuthor(authorId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Refresh failed.");
    } finally {
      setRefreshing(false);
    }
  }

  if (!author) {
    return (
      <main className="dashboard page-width">
        <Link href="/" className="back-link">
          ← Saved library
        </Link>
        <p className={error ? "alert alert-error" : "muted"}>{error || "Loading dashboard…"}</p>
      </main>
    );
  }

  const stats = author.analytics;
  const scholarLink = author.scholar_id.startsWith("local-")
    ? null
    : scholarProfileUrl(author.scholar_id);

  return (
    <main className="dashboard page-width">
      <Link href="/" className="back-link">
        ← Saved library
      </Link>

      <header className="dashboard-header">
        <ProfileHero author={author} />
        <ProfileActions
          author={author}
          scholarLink={scholarLink}
          canEdit={Boolean(auth?.unlocked)}
          refreshing={refreshing}
          onRefresh={refresh}
        />
      </header>

      {error && (
        <p className="alert alert-error" role="alert">
          {error}
        </p>
      )}

      {author.truncated && (
        <p className="alert alert-error">
          Only the first {stats.publication_count} publications were imported (page limit).
        </p>
      )}

      <section className="dashboard-section">
        <h2 className="dashboard-section-title">Scholar metrics</h2>
        <p className="dashboard-section-lead">Totals from the imported profile; recent values follow Google Scholar’s 5-year window.</p>
        <div className="stats">
          <Stat label="Citations" value={author.citations} note={scholarRecent(author.citations_recent)} tone="primary" />
          <Stat label="h-index" value={author.h_index} note={scholarRecent(author.h_index_recent)} tone="sage" />
          <Stat label="i10-index" value={author.i10_index} note={scholarRecent(author.i10_index_recent)} tone="sage" />
          <Stat
            label="Publications"
            value={stats.publication_count}
            note={author.truncated ? "truncated import" : "in this import"}
            tone="copper"
          />
          <Stat
            label="Mean citations"
            value={stats.mean_citations}
            note={`median ${formatCount(stats.median_citations)}`}
            tone="copper"
          />
          <Stat
            label="Uncited papers"
            value={stats.uncited_count}
            note={stats.publication_count > 0 ? `${Math.round((stats.uncited_count / stats.publication_count) * 100)}% of list` : undefined}
            tone="primary"
          />
        </div>
      </section>

      <div className="dashboard-panels">
        <SpotlightPublication author={author} />
        <ResearchInsights author={author} hideMostCited />
      </div>

      <section className="dashboard-section">
        <h2 className="dashboard-section-title">Trends</h2>
        <div className="grid">
        <ColumnChart title="Citations per year" unit="citations" data={stats.citations_per_year} tone="primary" />
        <ColumnChart
          title="Publications per year"
          unit="publications"
          data={stats.publications_per_year}
          tone="sage"
        />
        <RankedBars title="Top venues" data={stats.top_venues} tone="primary" />
        <RankedBars title="Frequent co-authors" data={stats.top_coauthors} tone="sage" />
        </div>
      </section>

      <section className="dashboard-section">
        <PublicationsTable publications={author.publications} />
      </section>
    </main>
  );
}

function ProfileHero({ author }: { author: AuthorDetail }) {
  return (
    <div className="profile-hero">
      <AuthorAvatar name={author.name} photoUrl={author.photo_url} scholarId={author.scholar_id} size="lg" />
      <div>
        <h1>{author.name}</h1>
        {author.affiliation && <p className="lead">{author.affiliation}</p>}
        <p className="muted">
          {author.email_domain && <>Verified email at {author.email_domain} · </>}
          Imported <ClientDateTime iso={author.imported_at} /> from{" "}
          {author.source === "live" ? "Google Scholar" : "a saved page"}
        </p>
        {author.interests.length > 0 && (
          <ul className="tags">
            {author.interests.map((interest) => (
              <li key={interest}>{interest}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

function ProfileActions({
  author,
  scholarLink,
  canEdit,
  refreshing,
  onRefresh,
}: {
  author: AuthorDetail;
  scholarLink: string | null;
  canEdit: boolean;
  refreshing: boolean;
  onRefresh: (id: number) => void;
}) {
  const [copied, setCopied] = useState(false);

  async function copyLink() {
    const url = `${window.location.origin}/authors/${author.id}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="profile-actions">
      {canEdit && canRefresh(author) && (
        <button type="button" disabled={refreshing} onClick={() => onRefresh(author.id)}>
          {refreshing ? "Refreshing…" : "Refresh from Scholar"}
        </button>
      )}
      {scholarLink && (
        <a className="button secondary" href={scholarLink} target="_blank" rel="noreferrer">
          Open Scholar profile
        </a>
      )}
      <a className="button secondary" href={api.exportUrl(author.id)}>
        Export CSV
      </a>
      <button type="button" className="secondary" onClick={copyLink}>
        {copied ? "Link copied" : "Copy dashboard link"}
      </button>
    </div>
  );
}