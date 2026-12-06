import { useState } from "react";

import type { Finding, ReviewIn } from "../lib/api";
import { SEVERITY, type SeverityLevel } from "../lib/severity";

const VERDICT: Record<string, string> = {
  confirmed: "Confirmed",
  severity_changed: "Severity changed",
  false_positive: "False positive",
  added_missed: "Added (missed by AI)",
};

type Props = {
  finding: Finding;
  canReview: boolean;
  busy: boolean;
  error?: string;
  onReview: (body: ReviewIn) => void;
};

export function ReviewActions({ finding, canReview, busy, error, onReview }: Props) {
  const [remarks, setRemarks] = useState("");
  const [sev, setSev] = useState(Math.max(2, finding.severity));
  const send = (body: ReviewIn) => onReview({ ...body, remarks: remarks.trim() || null });

  return (
    <div className="space-y-3 rounded-b-lg border border-t-0 border-sky-600 bg-white p-3 text-sm">
      {finding.reviews.length > 0 && (
        <ol className="space-y-1 text-xs text-slate-600" aria-label="Review history">
          {finding.reviews.map((r) => (
            <li key={r.id}>
              <b>{VERDICT[r.verdict] ?? r.verdict}</b> by {r.reviewer_name}
              {r.old_severity != null && r.new_severity != null && r.old_severity !== r.new_severity && (
                <> ({r.old_severity} → {r.new_severity})</>
              )}{" "}
              · {new Date(r.created_at).toLocaleString("en-IN")}
              {r.remarks && <span className="block text-slate-500">“{r.remarks}”</span>}
            </li>
          ))}
        </ol>
      )}
      {finding.source === "ai" &&
        (canReview ? (
          <>
            <textarea
              value={remarks}
              onChange={(e) => setRemarks(e.target.value)}
              placeholder="Remarks (required for false positive)"
              aria-label="Remarks"
              rows={2}
              className="w-full rounded-md border border-slate-300 p-2"
            />
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => send({ verdict: "confirmed" })}
                className="rounded-md bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                Confirm
              </button>
              <button
                type="button"
                disabled={busy || !remarks.trim()}
                title={remarks.trim() ? "" : "Add remarks first"}
                onClick={() => send({ verdict: "false_positive" })}
                className="rounded-md bg-slate-600 px-3 py-1.5 font-medium text-white hover:bg-slate-700 disabled:opacity-50"
              >
                False positive
              </button>
              <span className="flex items-center gap-1">
                <select
                  value={sev}
                  onChange={(e) => setSev(Number(e.target.value))}
                  aria-label="New severity"
                  className="rounded-md border border-slate-300 px-1.5 py-1.5"
                >
                  {([2, 3, 4] as SeverityLevel[]).map((l) => (
                    <option key={l} value={l}>
                      {l} · {SEVERITY[l].label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={busy || sev === finding.severity}
                  onClick={() => send({ verdict: "severity_changed", new_severity: sev })}
                  className="rounded-md border border-slate-400 px-3 py-1.5 font-medium hover:bg-slate-100 disabled:opacity-50"
                >
                  Change severity
                </button>
              </span>
            </div>
          </>
        ) : (
          <p className="text-xs text-amber-700">Choose who you are acting as (top right) to review.</p>
        ))}
      {error && <p className="text-xs text-red-600">{error}</p>}
    </div>
  );
}
