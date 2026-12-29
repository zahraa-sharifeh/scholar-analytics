"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { AuthorCard } from "@/components/AuthorCard";
import { ClientOnly } from "@/components/ClientOnly";
import { OwnerAccessBar } from "@/components/OwnerAccessBar";
import { api, canRefresh, type AuthStatus, type AuthorDetail, type AuthorSummary } from "@/lib/api";
import { LibraryStatsBanner } from "@/components/LibraryStats";
import { scholarProfileUrl, SAMPLE_AUTHORS } from "@/lib/samples";

export default function Home() {
  const router = useRouter();
  const [authors, setAuthors] = useState<AuthorSummary[] | null>(null);
  const [auth, setAuth] = useState<AuthStatus | null>(null);
  const [profile, setProfile] = useState("");
  const [htmlProfile, setHtmlProfile] = useState("");
  const [savedHtml, setSavedHtml] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [refreshing, setRefreshing] = useState<number | null>(null);
  const canEdit = Boolean(auth?.unlocked);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : "Something went wrong.");

  useEffect(() => {
    api.listAuthors().then(setAuthors).catch(fail);
    api.authStatus().then(setAuth).catch(() => setAuth({ configured: false, unlocked: false }));
  }, []);

  async function run(task: () => Promise<AuthorDetail>) {
    setBusy(true);
    setError("");
    try {
      const author = await task();
      router.push(`/authors/${author.id}`);
    } catch (e) {
      fail(e);
      setBusy(false);
    }
  }

  function analyzeSample(scholarId: string) {
    if (busy) return;
    const value = scholarProfileUrl(scholarId);
    setProfile(value);
    run(() => api.importProfile(value));
  }

  async function refresh(author: AuthorSummary) {
    setRefreshing(author.id);
    setError("");
    setNotice("");
    try {
      await api.refreshAuthor(author.id);
      setAuthors(await api.listAuthors());
      setNotice(`${author.name} is up to date.`);
    } catch (e) {
      fail(e);
    } finally {
      setRefreshing(null);
    }
  }

  async function remove(author: AuthorSummary) {
    if (!window.confirm(`Delete ${author.name} and the stored publications?`)) return;
    try {
      await api.deleteAuthor(author.id);
      setAuthors(await api.listAuthors());
    } catch (e) {
      fail(e);
    }
  }

  async function onHtmlFile(file: File | undefined) {
    if (!file) return;
    setSavedHtml(await file.text());
  }

  const savedByScholarId = useMemo(() => {
    const map = new Map<string, AuthorSummary>();
    authors?.forEach((a) => {
      if (!a.scholar_id.startsWith("local-")) map.set(a.scholar_id, a);
    });
    return map;
  }, [authors]);

  return (
    <main className="page">
      <section className="hero">
        <p className="eyebrow">Google Scholar profiles</p>
        <h1>Citation metrics, publication trends, venues, and co-authors from one profile.</h1>
        <p className="lead">
          Paste a Scholar author URL or id. Scholar Analytics reads the public profile and turns the publication list
          into a research dashboard. If Scholar blocks the automated lookup, save that Scholar page and import it below.
        </p>
        <LibraryStatsBanner />
      </section>

      {error && (
        <p className="alert alert-error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="alert alert-success" role="status">
          {notice}
        </p>
      )}

      <ClientOnly
        fallback={
          <div className="panel panel-accent search-panel" aria-hidden>
            <p className="muted">Loading…</p>
          </div>
        }
      >
        <OwnerAccessBar status={auth} onChange={setAuth} />
        {canEdit && (
          <form
            className="panel panel-accent search-panel"
            onSubmit={(e) => {
              e.preventDefault();
              run(() => api.importProfile(profile));
            }}
          >
            <label htmlFor="profile">Google Scholar profile URL or author ID</label>
            <div className="search-row">
              <input
                id="profile"
                value={profile}
                onChange={(e) => setProfile(e.target.value)}
                placeholder="https://scholar.google.com/citations?user=JicYPdAAAAAJ"
                autoComplete="off"
                required
              />
              <button type="submit" disabled={busy}>
                {busy ? "Analyzing…" : "Analyze profile"}
              </button>
            </div>
            <p className="muted">
              Large profiles take a few seconds because requests are deliberately spaced out.
            </p>
          </form>
        )}
      </ClientOnly>

      <section className="section">
        <div className="section-head">
          <h2>Try these authors</h2>
          <p className="section-lead">
            Geoffrey Hinton, Yann LeCun, and Yoshua Bengio. Analyze loads the dashboard; Open Scholar profile links to
            Google. If Scholar blocks the automated lookup, import a saved page instead.
          </p>
        </div>
        <div className="author-grid">
          {SAMPLE_AUTHORS.map((sample) => {
            const saved = savedByScholarId.get(sample.scholarId);
            return (
              <AuthorCard
                key={sample.scholarId}
                name={sample.name}
                affiliation={sample.affiliation}
                scholarId={sample.scholarId}
                photoUrl={saved?.photo_url}
                citations={saved?.citations}
                hIndex={saved?.h_index}
                i10Index={saved?.i10_index}
                href={saved ? `/authors/${saved.id}` : undefined}
                footer={
                  saved ? (
                    <div className="author-card-actions">
                      <Link href={`/authors/${saved.id}`} className="text-button">
                        Open dashboard
                      </Link>
                      {canEdit && (
                        <button type="button" className="text-button" onClick={() => analyzeSample(sample.scholarId)}>
                          Refresh from Scholar
                        </button>
                      )}
                      <a
                        className="text-button"
                        href={scholarProfileUrl(sample.scholarId)}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open Scholar profile
                      </a>
                    </div>
                  ) : undefined
                }
                onAnalyze={saved || !canEdit ? undefined : () => analyzeSample(sample.scholarId)}
              />
            );
          })}
        </div>
      </section>

      <section className="section">
        <div className="section-head">
          <h2>Saved library</h2>
          <p className="section-lead">
            Recent lookups and imported pages stay here so you can reopen them without scraping again.
          </p>
        </div>
        {authors === null && !error && <p className="muted">Loading…</p>}
        {authors?.length === 0 && (
          <p className="muted">No stored profiles yet. Analyze a Scholar URL or import a saved page.</p>
        )}
        {authors && authors.length > 0 && (
          <div className="author-grid">
            {authors.map((a) => (
              <AuthorCard
                key={a.id}
                name={a.name}
                affiliation={a.affiliation}
                photoUrl={a.photo_url}
                href={`/authors/${a.id}`}
                citations={a.citations}
                hIndex={a.h_index}
                i10Index={a.i10_index}
                footer={
                  <div className="author-card-actions">
                    <Link href={`/authors/${a.id}`} className="text-button">
                      Open dashboard
                    </Link>
                    <span className="muted">{a.source === "live" ? "Live import" : "Saved page"}</span>
                    {canEdit && canRefresh(a) && (
                      <button
                        type="button"
                        className="text-button"
                        disabled={refreshing !== null}
                        onClick={(e) => {
                          e.preventDefault();
                          refresh(a);
                        }}
                      >
                        {refreshing === a.id ? "Refreshing…" : "Refresh"}
                      </button>
                    )}
                    {canEdit && (
                      <button
                        type="button"
                        className="text-button danger"
                        onClick={(e) => {
                          e.preventDefault();
                          remove(a);
                        }}
                      >
                        Delete
                      </button>
                    )}
                  </div>
                }
              />
            ))}
          </div>
        )}
      </section>

      {canEdit && (
        <section className="section import-section">
          <div className="section-head">
            <h2>Import a saved profile page</h2>
            <p className="section-lead">
              If Scholar blocks the live lookup, save the author page in your browser and upload or paste the HTML here.
              The importer reads the page only and does not fetch any URL from the saved page.
            </p>
          </div>
          <ClientOnly
            fallback={
              <div className="panel search-panel" aria-hidden>
                <p className="muted">Loading…</p>
              </div>
            }
          >
            <form
              className="panel search-panel"
              onSubmit={(e) => {
                e.preventDefault();
                run(() => api.importFromHtml(savedHtml, htmlProfile || profile || undefined));
              }}
            >
              <label htmlFor="html-profile">Optional Google Scholar profile URL or author ID</label>
              <input
                id="html-profile"
                value={htmlProfile}
                onChange={(e) => setHtmlProfile(e.target.value)}
                placeholder="Optional profile URL or author ID"
                autoComplete="off"
              />
              <div className="file-input">
                <label htmlFor="html-file">Saved Google Scholar profile HTML file</label>
                <input
                  id="html-file"
                  type="file"
                  accept=".html,.htm,text/html"
                  onChange={(e) => onHtmlFile(e.target.files?.[0])}
                />
              </div>
              <label htmlFor="saved-html">Saved Google Scholar profile HTML</label>
              <textarea
                id="saved-html"
                value={savedHtml}
                onChange={(e) => setSavedHtml(e.target.value)}
                placeholder="Or paste the saved Scholar profile HTML here"
                spellCheck={false}
                autoCorrect="off"
                autoCapitalize="off"
                autoComplete="off"
                data-gramm={false}
                data-gramm_editor={false}
                data-enable-grammarly={false}
                required
              />
              <button type="submit" disabled={busy}>
                {busy ? "Importing…" : "Import saved page"}
              </button>
            </form>
          </ClientOnly>
        </section>
      )}
    </main>
  );
}