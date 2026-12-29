import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="page-width header-inner">
        <Link href="/" className="site-logo">
          <span className="logo-mark" aria-hidden="true" />
          Scholar Analytics
        </Link>
        <span className="header-tag">Research dashboards</span>
      </div>
    </header>
  );
}