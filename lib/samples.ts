export type SampleAuthor = {
  name: string;
  affiliation: string;
  scholarId: string;
};

export const SAMPLE_AUTHORS: SampleAuthor[] = [
  {
    name: "Geoffrey Hinton",
    affiliation: "Emeritus Prof. Computer Science, University of Toronto",
    scholarId: "JicYPdAAAAAJ",
  },
  {
    name: "Yann LeCun",
    affiliation: "Jacob T. Schwarz Professor, Courant Institute, New York University",
    scholarId: "JkluuXEAAAAJ",
  },
  {
    name: "Yoshua Bengio",
    affiliation: "Professor of computer science, University of Montreal, Mila, IVADO, CIFAR",
    scholarId: "nzn0du4AAAAJ",
  },
];

export function scholarProfileUrl(scholarId: string) {
  return `https://scholar.google.com/citations?user=${encodeURIComponent(scholarId)}`;
}

export function scholarPhotoUrl(scholarId: string) {
  return `https://scholar.googleusercontent.com/citations?view_op=medium_photo&user=${encodeURIComponent(scholarId)}`;
}

const SCHOLAR_ID_RE = /^[A-Za-z0-9_-]{12}$/;

export function extractScholarIdFromInput(value: string): string | null {
  const trimmed = value.trim();
  if (SCHOLAR_ID_RE.test(trimmed)) return trimmed;
  try {
    const parsed = new URL(trimmed.includes("://") ? trimmed : `https://${trimmed}`);
    if (/^scholar\.google\.[a-z]{2,3}(\.[a-z]{2})?$/.test(parsed.hostname)) {
      const user = parsed.searchParams.get("user") ?? "";
      if (SCHOLAR_ID_RE.test(user)) return user;
    }
  } catch {
    return null;
  }
  return null;
}