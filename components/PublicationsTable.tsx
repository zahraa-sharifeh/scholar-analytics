"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { ClientOnly } from "@/components/ClientOnly";
import type { Publication } from "@/lib/api";
import { safeHttpUrl } from "@/lib/format";

type SortKey = "title" | "year" | "citations";

const PAGE_SIZES = [25, 50, 100] as const;

export function PublicationsTable({ publications }: { publications: Publication[] }) {
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; ascending: boolean }>({ key: "citations", ascending: false });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<(typeof PAGE_SIZES)[number]>(25);

  const needle = query.trim().toLowerCase();
  const rows = useMemo(
    () =>
      publications
        .filter((p) => `${p.title} ${p.authors} ${p.venue} ${p.year ?? ""}`.toLowerCase().includes(needle))
        .sort((a, b) => {
          const order =
            sort.key === "title" ? a.title.localeCompare(b.title) : (a[sort.key] ?? 0) - (b[sort.key] ?? 0);
          return sort.ascending ? order : -order;
        }),
    [publications, needle, sort],
  );

  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
  const safePage = Math.min(page, totalPages);

  useEffect(() => {
    setPage(1);
  }, [query, sort.key, sort.ascending, pageSize]);

  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);

  const start = (safePage - 1) * pageSize;
  const pageRows = rows.slice(start, start + pageSize);

  const header = (key: SortKey, label: string, className?: string) => (
    <th className={className} aria-sort={sort.key === key ? (sort.ascending ? "ascending" : "descending") : "none"}>
      <button
        type="button"
        className="link th-sort"
        onClick={() => setSort({ key, ascending: sort.key === key ? !sort.ascending : key === "title" })}
      >
        {label} {sort.key === key ? (sort.ascending ? "↑" : "↓") : ""}
      </button>
    </th>
  );

  return (
    <section className="panel table-panel pub-panel">
      <div className="table-panel-head">
        <h2>Publications</h2>
      </div>

      <TableToolbar
        query={query}
        onQuery={setQuery}
        pageSize={pageSize}
        onPageSize={setPageSize}
        recordSummary={
          rows.length === publications.length
            ? `${publications.length.toLocaleString("en-US")} records`
            : `${rows.length.toLocaleString("en-US")} matching · ${publications.length.toLocaleString("en-US")} total`
        }
      />

      <TableRange
        page={safePage}
        totalPages={totalPages}
        start={start}
        end={Math.min(start + pageSize, rows.length)}
        total={rows.length}
      />

      <div className="scroll pub-table-wrap">
        <table className="pub-table">
          <thead>
            <tr>
              {header("title", "Title")}
              {header("year", "Year", "num")}
              {header("citations", "Cited by", "num")}
            </tr>
          </thead>
          <tbody>
            {pageRows.length === 0 && (
              <tr>
                <td colSpan={3} className="empty-cell">
                  No publications match this filter.
                </td>
              </tr>
            )}
            {pageRows.map((p, i) => {
              const safeUrl = safeHttpUrl(p.url);
              return (
              <tr key={`${p.title}-${start + i}`}>
                <td className="pub-title-cell">
                  {safeUrl ? (
                    <a className="pub-title" href={safeUrl} target="_blank" rel="noreferrer">
                      {p.title}
                    </a>
                  ) : (
                    <span className="pub-title">{p.title}</span>
                  )}
                  {(p.authors || p.venue) && (
                    <div className="pub-meta">{[p.authors, p.venue].filter(Boolean).join(" · ")}</div>
                  )}
                </td>
                <td className="num pub-year">{p.year ?? "—"}</td>
                <td className="num pub-cites">{p.citations.toLocaleString("en-US")}</td>
              </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <PaginationBar page={safePage} totalPages={totalPages} onPage={setPage} />
      )}
    </section>
  );
}

function TableToolbar({
  query,
  onQuery,
  pageSize,
  onPageSize,
  recordSummary,
}: {
  query: string;
  onQuery: (q: string) => void;
  pageSize: number;
  onPageSize: (n: (typeof PAGE_SIZES)[number]) => void;
  recordSummary: string;
}) {
  return (
    <ClientToolbar>
      <input
        type="search"
        value={query}
        onChange={(e) => onQuery(e.target.value)}
        placeholder="Filter by title, author, venue or year"
        aria-label="Filter publications"
        autoComplete="off"
      />
      <div className="table-toolbar-side">
        <span className="record-summary">{recordSummary}</span>
        <label className="page-size-label">
          <span>Per page</span>
          <select
            className="page-size-select"
            value={pageSize}
            onChange={(e) => onPageSize(Number(e.target.value) as (typeof PAGE_SIZES)[number])}
            aria-label="Publications per page"
          >
            {PAGE_SIZES.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
      </div>
    </ClientToolbar>
  );
}

function ClientToolbar({ children }: { children: ReactNode }) {
  return (
    <ClientOnly fallback={<p className="muted">Loading filter…</p>}>
      <div className="table-toolbar">{children}</div>
    </ClientOnly>
  );
}

function TableRange({
  page,
  totalPages,
  start,
  end,
  total,
}: {
  page: number;
  totalPages: number;
  start: number;
  end: number;
  total: number;
}) {
  if (total === 0) return null;
  return (
    <div className="table-range">
      <span>
        Showing {start + 1}–{end} of {total}
      </span>
      {totalPages > 1 && (
        <span className="muted">
          Page {page} of {totalPages}
        </span>
      )}
    </div>
  );
}

function PaginationBar({
  page,
  totalPages,
  onPage,
}: {
  page: number;
  totalPages: number;
  onPage: (p: number) => void;
}) {
  const pages = useMemo(() => buildPageList(page, totalPages), [page, totalPages]);

  return (
    <nav className="pagination" aria-label="Publication pages">
      <button type="button" className="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <div className="pagination-pages">
        {pages.map((token, i) =>
          token === "…" ? (
            <span key={`gap-${i}`} className="pagination-ellipsis" aria-hidden>
              …
            </span>
          ) : (
            <button
              key={token}
              type="button"
              className={token === page ? "pagination-page is-active" : "pagination-page secondary"}
              aria-current={token === page ? "page" : undefined}
              onClick={() => onPage(token)}
            >
              {token}
            </button>
          ),
        )}
      </div>
      <button
        type="button"
        className="secondary"
        disabled={page >= totalPages}
        onClick={() => onPage(page + 1)}
      >
        Next
      </button>
    </nav>
  );
}

function buildPageList(current: number, total: number): Array<number | "…"> {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
  const out: Array<number | "…"> = [1];
  if (current > 3) out.push("…");
  const from = Math.max(2, current - 1);
  const to = Math.min(total - 1, current + 1);
  for (let p = from; p <= to; p++) out.push(p);
  if (current < total - 2) out.push("…");
  out.push(total);
  return out;
}