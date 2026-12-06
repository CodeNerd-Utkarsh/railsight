import type { ReactNode } from "react";

import type { CapturedImage, Finding } from "../lib/api";
import { humanise } from "../lib/severity";
import { SeverityBadge } from "./SeverityBadge";

export type Lang = "en" | "hi";

type Props = {
  findings: Finding[];
  images: CapturedImage[];
  lang: Lang;
  onLang: (l: Lang) => void;
  selectedId?: string;
  onSelect: (f: Finding) => void;
  /** Rendered under the selected finding (review actions). */
  renderSelected?: (f: Finding) => ReactNode;
};

export function FindingsPanel(props: Props) {
  const { findings, images, lang, onLang, selectedId, onSelect, renderSelected } = props;
  const camera = (id: string | null) => images.find((i) => i.id === id)?.camera_id ?? "—";
  return (
    <section aria-label="Findings" className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">
          Findings <span className="text-slate-400">({findings.length})</span>
        </h2>
        <div role="group" aria-label="Language" className="flex overflow-hidden rounded-md border border-slate-300 text-xs">
          {(["en", "hi"] as const).map((l) => (
            <button
              key={l}
              type="button"
              aria-pressed={lang === l}
              onClick={() => onLang(l)}
              className={`px-2.5 py-1 ${lang === l ? "bg-slate-800 text-white" : "bg-white hover:bg-slate-100"}`}
            >
              {l === "en" ? "English" : "हिन्दी"}
            </button>
          ))}
        </div>
      </div>
      {findings.length === 0 && (
        <p className="rounded-lg border border-dashed border-slate-300 p-4 text-sm text-slate-500">
          No defects reported on the inspected views.
        </p>
      )}
      <ul className="space-y-2">
        {findings.map((f) => (
          <li key={f.id}>
            <button
              type="button"
              onClick={() => onSelect(f)}
              aria-pressed={selectedId === f.id}
              className={`w-full rounded-lg border p-3 text-left text-sm transition ${selectedId === f.id ? "border-sky-600 bg-sky-50" : "border-slate-200 bg-white hover:border-slate-400"}`}
            >
              <div className="flex items-center justify-between gap-2">
                <SeverityBadge level={f.severity} />
                <span className="text-xs text-slate-500">
                  {camera(f.image_id)}
                  {f.confidence != null && ` · ${Math.round(f.confidence * 100)}%`}
                </span>
              </div>
              <p className="mt-1.5" lang={lang}>
                {(lang === "hi" ? f.description_hi : f.description_en) ??
                  `${humanise(f.component)}: ${humanise(f.defect_type)}`}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                {humanise(f.component)} · {humanise(f.defect_type)} · {f.source === "human" ? "added by reviewer" : f.model_version}
                {f.reviews.length > 0 && ` · ${f.reviews.length} review${f.reviews.length > 1 ? "s" : ""}`}
                {f.final_severity != null && f.final_severity !== f.ai_severity && ` · AI said ${f.ai_severity}`}
              </p>
            </button>
            {selectedId === f.id && renderSelected?.(f)}
          </li>
        ))}
      </ul>
    </section>
  );
}
