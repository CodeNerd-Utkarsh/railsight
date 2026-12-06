// docs/project01.md §6 — severity model
export const SEVERITY = {
  0: { label: "Not inspected", className: "bg-slate-200 text-slate-700" },
  1: { label: "Fine & Operational", className: "bg-emerald-100 text-emerald-800" },
  2: { label: "Maintenance needed", className: "bg-yellow-100 text-yellow-800" },
  3: { label: "Inspect at next station", className: "bg-orange-100 text-orange-800" },
  4: { label: "Critical", className: "bg-red-600 text-white" },
} as const;

export type SeverityLevel = keyof typeof SEVERITY;
