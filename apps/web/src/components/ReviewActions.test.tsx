import { fireEvent, render, screen } from "@testing-library/react";

import type { Finding } from "../lib/api";
import { ReviewActions } from "./ReviewActions";

const f: Finding = {
  id: "f1",
  image_id: "i1",
  component: "spring",
  defect_type: "broken",
  geometry: {},
  measurement: null,
  confidence: 0.9,
  ai_severity: 4,
  final_severity: 3,
  severity: 3,
  description_en: null,
  description_hi: null,
  model_version: "mock-fixture-v1",
  source: "ai",
  reviews: [
    {
      id: "r1",
      reviewer_id: "u1",
      reviewer_name: "Ravi Kumar",
      verdict: "severity_changed",
      old_severity: 4,
      new_severity: 3,
      remarks: "Outer coil only",
      created_at: "2026-12-06T10:00:00Z",
    },
  ],
};

describe("ReviewActions", () => {
  it("shows the history and requires remarks for a false positive", () => {
    const onReview = vi.fn();
    render(<ReviewActions finding={f} canReview busy={false} onReview={onReview} />);
    expect(screen.getByRole("list", { name: "Review history" })).toHaveTextContent(
      /Severity changed by Ravi Kumar \(4 → 3\)/,
    );
    const fp = screen.getByRole("button", { name: "False positive" });
    expect(fp).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Remarks"), { target: { value: "shadow" } });
    fireEvent.click(fp);
    expect(onReview).toHaveBeenCalledWith({ verdict: "false_positive", remarks: "shadow" });
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));
    expect(onReview).toHaveBeenLastCalledWith({ verdict: "confirmed", remarks: "shadow" });
  });

  it("asks for an acting user before reviewing", () => {
    render(<ReviewActions finding={f} canReview={false} busy={false} onReview={() => {}} />);
    expect(screen.queryByRole("button", { name: "Confirm" })).toBeNull();
    expect(screen.getByText(/acting as/)).toBeInTheDocument();
  });
});
