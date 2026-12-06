import { render, screen } from "@testing-library/react";

import { SeverityBadge } from "./SeverityBadge";

describe("SeverityBadge", () => {
  it("renders the IR severity label", () => {
    render(<SeverityBadge level={4} />);
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });

  it("treats unknown levels as not inspected, never as fine", () => {
    render(<SeverityBadge level={99} />);
    expect(screen.getByText("Not inspected")).toBeInTheDocument();
  });
});
