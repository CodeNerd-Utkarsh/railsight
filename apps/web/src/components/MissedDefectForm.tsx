import { useState } from "react";

import { COMPONENTS } from "../lib/defects";
import { SEVERITY, type SeverityLevel, humanise } from "../lib/severity";

export type MissedDefect = {
  component: string;
  defect_type: string;
  severity: number;
  remarks: string | null;
};

type Props = {
  busy: boolean;
  error?: string;
  onSubmit: (d: MissedDefect) => void;
  onCancel: () => void;
};

export function MissedDefectForm({ busy, error, onSubmit, onCancel }: Props) {
  const [component, setComponent] = useState("underframe");
  const [defect, setDefect] = useState(COMPONENTS.underframe[0]);
  const [severity, setSeverity] = useState(3);
  const [remarks, setRemarks] = useState("");

  return (
    <form
      aria-label="Add missed defect"
      className="flex flex-wrap items-end gap-3 rounded-lg border border-sky-700 bg-sky-50 p-3 text-sm"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({ component, defect_type: defect, severity, remarks: remarks.trim() || null });
      }}
    >
      <label className="flex flex-col gap-1">
        Component
        <select
          value={component}
          onChange={(e) => {
            setComponent(e.target.value);
            setDefect(COMPONENTS[e.target.value][0]);
          }}
          className="rounded-md border border-slate-300 px-2 py-1.5"
        >
          {Object.keys(COMPONENTS).map((c) => (
            <option key={c} value={c}>
              {humanise(c)}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        Defect
        <select
          value={defect}
          onChange={(e) => setDefect(e.target.value)}
          className="rounded-md border border-slate-300 px-2 py-1.5"
        >
          {COMPONENTS[component].map((d) => (
            <option key={d} value={d}>
              {humanise(d)}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        Severity
        <select
          value={severity}
          onChange={(e) => setSeverity(Number(e.target.value))}
          className="rounded-md border border-slate-300 px-2 py-1.5"
        >
          {([2, 3, 4] as SeverityLevel[]).map((l) => (
            <option key={l} value={l}>
              {l} · {SEVERITY[l].label}
            </option>
          ))}
        </select>
      </label>
      <label className="flex min-w-48 flex-1 flex-col gap-1">
        Remarks
        <input
          value={remarks}
          onChange={(e) => setRemarks(e.target.value)}
          placeholder="What did you see?"
          className="rounded-md border border-slate-300 px-2 py-1.5"
        />
      </label>
      <button
        type="submit"
        disabled={busy}
        className="rounded-md bg-sky-700 px-3 py-1.5 font-medium text-white hover:bg-sky-800 disabled:opacity-50"
      >
        Add finding
      </button>
      <button type="button" onClick={onCancel} className="px-2 py-1.5 text-slate-600 hover:underline">
        Cancel
      </button>
      {error && <p className="w-full text-xs text-red-600">{error}</p>}
    </form>
  );
}
