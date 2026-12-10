import { describe, expect, it } from "vitest";

import {
  errorMessage,
  formatBytes,
  formatSimilarity,
  highlightParts,
  pageLabel,
  statusLabel,
} from "./format";

describe("formatBytes", () => {
  it("formats byte counts", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2 KB");
    expect(formatBytes(5 * 1024 * 1024)).toBe("5 MB");
  });
});

describe("pageLabel", () => {
  it("uses a single page when the range is one page", () => {
    expect(pageLabel(3, 3)).toBe("p. 3");
  });

  it("uses a range otherwise", () => {
    expect(pageLabel(3, 5)).toBe("pp. 3–5");
  });
});

describe("formatSimilarity", () => {
  it("renders a rounded percentage and clamps to 0–1", () => {
    expect(formatSimilarity(0.824)).toBe("82%");
    expect(formatSimilarity(1.4)).toBe("100%");
    expect(formatSimilarity(-0.2)).toBe("0%");
  });
});

describe("statusLabel", () => {
  it("maps processing statuses to human labels", () => {
    expect(statusLabel("ready")).toBe("Ready");
    expect(statusLabel("failed")).toBe("Failed");
    expect(statusLabel("uploaded")).toBe("Queued");
  });
});

describe("highlightParts", () => {
  it("marks query terms while preserving the original text", () => {
    const parts = highlightParts("Gradient descent optimizes weights", "gradient weights");
    const matches = parts.filter((part) => part.match).map((part) => part.text.toLowerCase());
    expect(matches).toContain("gradient");
    expect(matches).toContain("weights");
    expect(parts.map((part) => part.text).join("")).toBe("Gradient descent optimizes weights");
  });

  it("ignores very short query terms", () => {
    const parts = highlightParts("A test of retrieval", "a of");
    expect(parts.every((part) => !part.match)).toBe(true);
  });

  it("returns the text unchanged for an empty query", () => {
    expect(highlightParts("Some text", "")).toEqual([{ text: "Some text", match: false }]);
  });

  it("ignores common question words", () => {
    const parts = highlightParts(
      "The evaluation is limited",
      "What are the limitations of the evaluation?",
    );
    expect(parts.filter((part) => part.match).map((part) => part.text.toLowerCase())).toEqual([
      "evaluation",
    ]);
  });

  it("marks every occurrence of a term", () => {
    const parts = highlightParts("evaluation and evaluation", "evaluation");
    expect(parts.filter((part) => part.match)).toHaveLength(2);
  });
});

describe("errorMessage", () => {
  it("falls back for non-error values", () => {
    expect(errorMessage("boom")).toBe("Something went wrong. Please try again.");
    expect(errorMessage(new Error("specific"))).toBe("specific");
  });
});
