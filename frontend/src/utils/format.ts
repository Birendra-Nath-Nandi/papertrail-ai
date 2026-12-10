import type { ProcessingStatus } from "../types/api";

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** exponent;
  const formatted = value >= 10 || exponent === 0 ? String(Math.round(value)) : value.toFixed(1).replace(/\.0$/, "");
  return `${formatted} ${units[exponent]}`;
}

export function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function formatSimilarity(similarity: number): string {
  return `${Math.round(Math.min(Math.max(similarity, 0), 1) * 100)}%`;
}

export function pageLabel(start: number, end: number): string {
  return start === end ? `p. ${start}` : `pp. ${start}–${end}`;
}

const STATUS_LABELS: Record<ProcessingStatus, string> = {
  uploaded: "Queued",
  processing: "Processing",
  ready: "Ready",
  failed: "Failed",
};

export function statusLabel(status: ProcessingStatus): string {
  return STATUS_LABELS[status] ?? status;
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

export function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export interface HighlightPart {
  text: string;
  match: boolean;
}

// Highlighting every function word makes evidence harder to scan.
const STOP_WORDS = new Set([
  "about", "after", "again", "also", "and", "any", "are", "because", "been",
  "before", "being", "between", "both", "but", "can", "could", "did", "does",
  "doing", "during", "each", "for", "from", "had", "has", "have", "having",
  "her", "here", "hers", "him", "his", "how", "into", "its", "itself", "may",
  "more", "most", "not", "now", "only", "other", "our", "ours", "out", "over",
  "own", "same", "she", "should", "some", "such", "than", "that", "the",
  "their", "theirs", "them", "then", "there", "these", "they", "this", "those",
  "through", "too", "under", "until", "use", "used", "using", "very", "was",
  "were", "what", "when", "where", "which", "while", "who", "whom", "why",
  "will", "with", "would", "you", "your", "yours",
]);

export function highlightParts(text: string, query: string): HighlightPart[] {
  const terms = Array.from(
    new Set(
      query
        .toLowerCase()
        .split(/\s+/)
        .map((term) => term.replace(/[^\p{L}\p{N}]/gu, ""))
        .filter((term) => term.length >= 3 && !STOP_WORDS.has(term)),
    ),
  );
  if (!terms.length) return [{ text, match: false }];
  const matchedTerms = new Set(terms);
  const pattern = new RegExp(`(${terms.map(escapeRegExp).join("|")})`, "gi");
  return text
    .split(pattern)
    .filter((part) => part !== "")
    .map((part) => ({ text: part, match: matchedTerms.has(part.toLowerCase()) }));
}
