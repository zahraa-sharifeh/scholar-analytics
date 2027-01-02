"use client";

import { useEffect, useState } from "react";
import { api, type LibraryStats as LibraryStatsData } from "@/lib/api";
import { formatCount } from "@/lib/format";

export function LibraryStatsBanner() {
  const [stats, setStats] = useState<LibraryStatsData | null>(null);

  useEffect(() => {
    api.libraryStats().then(setStats).catch(() => setStats(null));
  }, []);

  if (!stats || stats.author_count === 0) return null;

  return (
    <div className="library-stats" role="status">
      <span>
        <strong>{formatCount(stats.author_count)}</strong> authors saved
      </span>
      <span className="library-stats-sep" aria-hidden="true" />
      <span>
        <strong>{formatCount(stats.publication_count)}</strong> publications indexed
      </span>
    </div>
  );
}