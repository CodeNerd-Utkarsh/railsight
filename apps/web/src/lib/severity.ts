// docs/project01.md §6 — severity model
export const SEVERITY = {
  0: {
    label: "Not inspected",
    short: "Not insp.",
    className: "bg-slate-200 text-slate-700",
    block: "bg-slate-300 text-slate-800 bg-[repeating-linear-gradient(45deg,transparent,transparent_4px,rgba(255,255,255,.5)_4px,rgba(255,255,255,.5)_8px)]",
  },
  1: {
    label: "Fine & Operational",
    short: "Fine",
    className: "bg-emerald-100 text-emerald-800",
    block: "bg-emerald-500 text-white",
  },
  2: {
    label: "Maintenance needed",
    short: "Maint.",
    className: "bg-yellow-100 text-yellow-800",
    block: "bg-yellow-400 text-yellow-950",
  },
  3: {
    label: "Inspect at next station",
    short: "Next stn",
    className: "bg-orange-100 text-orange-800",
    block: "bg-orange-500 text-white",
  },
  4: {
    label: "Critical",
    short: "CRITICAL",
    className: "bg-red-600 text-white",
    block: "bg-red-600 text-white ring-4 ring-red-300",
  },
} as const;

export type SeverityLevel = keyof typeof SEVERITY;

export function severity(level: number) {
  return SEVERITY[(level in SEVERITY ? level : 0) as SeverityLevel];
}
