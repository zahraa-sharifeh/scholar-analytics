import Link from "next/link";
import type { ReactNode } from "react";
import { AuthorAvatar } from "@/components/AuthorAvatar";
import { formatCount } from "@/lib/format";
import { scholarProfileUrl } from "@/lib/samples";

type Props = {
  name: string;
  affiliation: string | null;
  scholarId?: string;
  href?: string;
  citations?: number | null;
  hIndex?: number | null;
  i10Index?: number | null;
  photoUrl?: string | null;
  footer?: ReactNode;
  onAnalyze?: () => void;
};

export function AuthorCard({
  name,
  affiliation,
  scholarId,
  href,
  citations,
  hIndex,
  i10Index,
  photoUrl,
  footer,
  onAnalyze,
}: Props) {
  const body = (
    <>
      <div className="author-card-top">
        <AuthorAvatar name={name} photoUrl={photoUrl} scholarId={scholarId} />
        <div>
          <p className="author-card-name">
            {href && footer ? (
              <Link href={href} className="author-card-title-link">
                {name}
              </Link>
            ) : (
              name
            )}
          </p>
          {affiliation && <p className="author-card-affil">{affiliation}</p>}
          {(citations !== undefined || hIndex !== undefined) && (
            <p className="author-card-metrics">
              {citations !== undefined && <span className="metric-pill">{formatCount(citations)} cites</span>}
              {hIndex !== undefined && <span className="metric-pill">h-index {formatCount(hIndex)}</span>}
              {i10Index !== undefined && i10Index !== null && (
                <span className="metric-pill metric-pill-alt">i10 {formatCount(i10Index)}</span>
              )}
            </p>
          )}
        </div>
      </div>
      {footer ?? (
        <div className="author-card-actions">
          {onAnalyze ? (
            <button type="button" className="text-button" onClick={onAnalyze}>
              Analyze profile
            </button>
          ) : null}
          {scholarId ? (
            <a
              className="text-button"
              href={scholarProfileUrl(scholarId)}
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
            >
              Open Scholar profile
            </a>
          ) : null}
        </div>
      )}
    </>
  );

  if (href && !footer) {
    return (
      <Link href={href} className="author-card">
        {body}
      </Link>
    );
  }

  return (
    <article className="author-card author-card-static">
      {body}
    </article>
  );
}