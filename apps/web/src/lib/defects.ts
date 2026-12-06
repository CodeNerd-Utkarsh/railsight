// Components and defect types a reviewer can pick when adding a missed defect
// (docs/project01.md §5). Keys match the API's severity rules.
export const COMPONENTS: Record<string, string[]> = {
  brake_block: ["missing", "worn_below_limit"],
  brake_pad: ["missing"],
  spring: ["broken"],
  wheel: ["flat", "crack", "thin_flange"],
  axle_box: ["cover_bolts_missing"],
  underframe: ["hanging_part"],
  bogie: ["foreign_object"],
  damper: ["oil_leak"],
  equipment_box: ["cover_open"],
  coupler: ["knuckle_pin_missing"],
};
