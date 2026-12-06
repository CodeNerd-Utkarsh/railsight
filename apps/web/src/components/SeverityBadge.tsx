import { SEVERITY, type SeverityLevel } from "../lib/severity";

export function SeverityBadge({ level }: { level: number }) {
  const s = SEVERITY[(level in SEVERITY ? level : 0) as SeverityLevel];
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${s.className}`}>
      {s.label}
    </span>
  );
}
