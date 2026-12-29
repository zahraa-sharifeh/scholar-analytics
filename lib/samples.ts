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