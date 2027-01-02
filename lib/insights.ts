import type { AuthorDetail, CountItem, Publication } from "@/lib/api";

export type ResearchInsight = {
  title: string;
  value: string;
  detail?: string;
};

export function topPublication(publications: Publication[]): Publication | null {
  if (publications.length === 0) return null;
  return publications.reduce((best, p) => (p.citations > best.citations ? p : best));
}

export function peakYear(items: CountItem[]): CountItem | null {
  if (items.length === 0) return null;
  return items.reduce((best, item) => (item.count > best.count ? item : best));
}

export function careerSpan(publications: Publication[]): string | null {
  const years = publications.map((p) => p.year).filter((y): y is number => y !== null);
  if (years.length === 0) return null;
  const min = Math.min(...years);
  const max = Math.max(...years);
  return min === max ? String(min) : `${min}–${max}`;
}

export function buildInsights(author: AuthorDetail): ResearchInsight[] {
  const { analytics: stats } = author;
  const top = topPublication(author.publications);
  const pubPeak = peakYear(stats.publications_per_year);
  const citePeak = peakYear(stats.citations_per_year);
  const span = careerSpan(author.publications);

  const insights: ResearchInsight[] = [];

  if (top && top.citations > 0) {
    insights.push({
      title: "Most cited paper",
      value: `${top.citations.toLocaleString("en-US")} citations`,
      detail: top.title,
    });
  }

  if (pubPeak && pubPeak.count > 0) {
    insights.push({
      title: "Most productive year",
      value: `${pubPeak.count} papers in ${pubPeak.label}`,
    });
  }

  if (citePeak && citePeak.count > 0) {
    insights.push({
      title: "Peak citation year",
      value: `${citePeak.count.toLocaleString("en-US")} citations in ${citePeak.label}`,
    });
  }

  if (span) {
    insights.push({
      title: "Publication years",
      value: span,
      detail: `${stats.publication_count} papers in this import`,
    });
  }

  if (author.h_index !== null && stats.computed_h_index > 0) {
    const matches = author.h_index === stats.computed_h_index;
    insights.push({
      title: "h-index check",
      value: matches ? String(author.h_index) : `${author.h_index} / ${stats.computed_h_index}`,
      detail: matches ? "Scholar profile matches this publication list" : "Scholar total vs computed from imported papers",
    });
  }

  return insights;
}