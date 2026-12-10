import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { StatusBadge } from "./StatusBadge";

describe("StatusBadge", () => {
  it("renders the human-readable status", () => {
    render(<StatusBadge status="ready" />);
    expect(screen.getByText("Ready")).toBeInTheDocument();
  });

  it("exposes the status through a class", () => {
    const { container } = render(<StatusBadge status="failed" />);
    expect(container.querySelector(".status-badge")).toHaveClass("status-failed");
  });
});
