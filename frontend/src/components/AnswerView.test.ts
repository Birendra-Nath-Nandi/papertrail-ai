import { describe, expect, it } from "vitest";

import { citationMarkup } from "./AnswerView";

describe("citationMarkup", () => {
  it("links single citations", () => {
    expect(citationMarkup("Grounded [1].")).toBe("Grounded [1](#cite-1).");
  });

  it("separates adjacent citations so they do not read as one number", () => {
    expect(citationMarkup("Supported [1][4].")).toBe(
      "Supported [1](#cite-1) [4](#cite-4).",
    );
  });
});