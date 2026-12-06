import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";

import type { CapturedImage, Finding } from "../lib/api";
import { FindingsPanel, type Lang } from "./FindingsPanel";

const img: CapturedImage = {
  id: "img1",
  camera_id: "SIDE_L_B1",
  view: "left",
  bogie: 1,
  axle: null,
  file_name: "a.png",
  upload_status: "verified",
  quality_ok: true,
  failure_reason: null,
  url: "http://s3/a.png",
};

const finding: Finding = {
  id: "f1",
  image_id: "img1",
  component: "brake_block",
  defect_type: "missing",
  geometry: { type: "bbox", x: 0.1, y: 0.1, w: 0.1, h: 0.1 },
  measurement: null,
  confidence: 0.97,
  ai_severity: 4,
  final_severity: null,
  severity: 4,
  description_en: "Brake block missing (left side, bogie 1).",
  description_hi: "ब्रेक ब्लॉक गायब है (बायाँ भाग, बोगी 1)।",
  model_version: "mock-fixture-v1",
  source: "ai",
  reviews: [],
};

function Harness({ onSelect = () => {} }: { onSelect?: (f: Finding) => void }) {
  const [lang, setLang] = useState<Lang>("en");
  return (
    <FindingsPanel findings={[finding]} images={[img]} lang={lang} onLang={setLang} onSelect={onSelect} />
  );
}

describe("FindingsPanel", () => {
  it("switches the description between English and Hindi", () => {
    render(<Harness />);
    expect(screen.getByText(/Brake block missing/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "हिन्दी" }));
    expect(screen.getByText(/ब्रेक ब्लॉक गायब है/)).toBeInTheDocument();
    expect(screen.getByText(/SIDE_L_B1 · 97%/)).toBeInTheDocument();
  });

  it("selects a finding", () => {
    const onSelect = vi.fn();
    render(<Harness onSelect={onSelect} />);
    fireEvent.click(screen.getByRole("button", { name: /Critical/ }));
    expect(onSelect).toHaveBeenCalledWith(finding);
  });
});
