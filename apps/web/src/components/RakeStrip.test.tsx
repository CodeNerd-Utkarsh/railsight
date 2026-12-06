import { fireEvent, render, screen } from "@testing-library/react";

import type { VehicleInTrain } from "../lib/api";
import { RakeStrip } from "./RakeStrip";

const v = (over: Partial<VehicleInTrain>): VehicleInTrain => ({
  id: "id",
  position: 1,
  vehicle_no: "31101695215",
  stock_type: "WAGON",
  type_code: "BOXNHL",
  severity: 1,
  coverage_pct: 100,
  summary_en: null,
  summary_hi: null,
  review_status: "pending",
  inspected: true,
  findings: 0,
  images: 5,
  id_resolved_by: "rfid",
  id_flag: null,
  ...over,
});

describe("RakeStrip", () => {
  it("labels each vehicle with position, number and severity", () => {
    render(
      <RakeStrip
        vehicles={[
          v({ id: "a", position: 1, stock_type: "LOCO", vehicle_no: "30245" }),
          v({ id: "b", position: 2, severity: 4 }),
          v({ id: "c", position: 3, severity: 0, id_flag: "invalid_number" }),
          v({ id: "d", position: 4, inspected: false, severity: 0 }),
        ]}
      />,
    );
    expect(screen.getByRole("button", { name: /#2 31101695215 · BOXNHL · Critical/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /#3 .*Not inspected.*check-digit/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /#4 .*Inspection pending/ })).toBeInTheDocument();
  });

  it("reports the selected vehicle", () => {
    const onSelect = vi.fn();
    render(<RakeStrip vehicles={[v({ id: "x", position: 7 })]} onSelect={onSelect} />);
    fireEvent.click(screen.getByRole("button", { name: /#7/ }));
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({ id: "x" }));
  });
});
