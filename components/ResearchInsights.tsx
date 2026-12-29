import type { AuthorDetail } from "@/lib/api";
import { buildInsights } from "@/lib/insights";
import { formatCount, safeHttpUrl } from "@/lib/format";

export function ResearchInsights({ author, hideMostCited = false }: { author: AuthorDetail; hideMostCited?: boolean }) {
  const insights = buildInsights(author).filter(
    (item) => !hideMostCited || item.title !== "Most cited paper",
  );
  if (insights.length === 0) return null;

  return (
    <section className="panel insights-panel">
      <div className="section-head insights-head">
        <h2>Research highlights</h2>
        <p className="section-lead">Quick signals from the imported publication list and Scholar metrics.</p>
      </div>
      <ul className="insights-grid" data-count={insights.length}>
        {insights.map((item) => (
          <li key={item.title} className="insight-card">
            <span className="insight-title">{item.title}</span>
            <strong className="insight-value">{item.value}</strong>
            {item.detail && <p className="insight-detail">{item.detail}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function SpotlightPublication({ author }: { author: AuthorDetail }) {
  const top = author.publications.reduce<AuthorDetail["publications"][0] | null>(
    (best, p) => (!best || p.citations > best.citations ? p : best),
    null,
  );

  if (!top || top.citations === 0) return null;

  const safeUrl = safeHttpUrl(top.url);

  return (
    <section className="panel spotlight-panel">
      <p className="spotlight-eyebrow">Top cited work in this import</p>
      {safeUrl ? (
        <a className="spotlight-title" href={safeUrl} target="_blank" rel="noreferrer">
          {top.title}
        </a>
      ) : (
        <p className="spotlight-title">{top.title}</p>
      )}
      <p className="spotlight-meta">
        {[top.authors, top.venue, top.year].filter(Boolean).join(" · ")}
      </p>
      <p className="spotlight-metric">
        <strong>{formatCount(top.citations)}</strong> citations
      </p>
    </section>
  );
}