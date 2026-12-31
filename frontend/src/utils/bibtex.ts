import type { Paper } from "../types";

function escapeTex(value: string): string {
  const escapes: Record<string, string> = {
    "\\": "\\textbackslash{}",
    "~": "\\textasciitilde{}",
    "^": "\\textasciicircum{}",
  };
  return value.trim().replace(/\s+/g, " ").replace(/[\\{}$&#%_^~]/g, (c) => escapes[c] ?? "\\" + c);
}

export function formatBibTeX(paper: Pick<Paper, "id" | "title" | "authors" | "publication_year" | "venue">): string {
  const title = paper.title.trim() || "Untitled";
  const word = title.normalize("NFKD").match(/[a-z0-9]+/i)?.[0] ?? "paper";
  const suffix = paper.id.replace(/[^a-z0-9]/gi, "").slice(-8);
  const key = [word.toLowerCase(), paper.publication_year, suffix].filter(Boolean).join("-");
  const fields = ["title = {{" + escapeTex(title) + "}}"];
  // Library metadata uses comma-separated display names, including "et al." in demo data.
  const names = paper.authors?.split(/[,;]|\s+and\s+/i).map((name) => name.trim()).filter(Boolean);
  if (names?.length) {
    const authors = names.map((name) => /^et al\.?$/i.test(name) ? "others" : escapeTex(name));
    fields.push("author = {" + authors.join(" and ") + "}");
  }
  if (paper.publication_year) fields.push("year = {" + paper.publication_year + "}");
  // The venue alone does not tell us whether this is a journal or conference paper.
  if (paper.venue?.trim()) fields.push("howpublished = {" + escapeTex(paper.venue) + "}");
  return "@misc{" + key + ",\n  " + fields.join(",\n  ") + "\n}";
}
