import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { ID_FLAG, RakeStrip } from "../components/RakeStrip";
import { SeverityBadge } from "../components/SeverityBadge";
import { ApiError, api, type VehicleInTrain } from "../lib/api";
import { SEVERITY } from "../lib/severity";

const LEVELS = [4, 3, 2, 0, 1] as const;

export function TrainPassDetailPage() {
  const { id = "" } = useParams();
  const [selectedId, setSelectedId] = useState<string>();
  const [attentionOnly, setAttentionOnly] = useState(false);
  const { data, isLoading, error } = useQuery({
    queryKey: ["train-pass", id],
    queryFn: () => api.trainPass(id),
    // Poll while the worker is still inspecting; stop once the pass is complete.
    refetchInterval: (q) => (q.state.data?.status === "complete" ? false : 2000),
  });

  if (isLoading) return <p className="text-slate-500">Loading…</p>;
  if (error || !data)
    return (
      <p className="text-red-600">
        {error instanceof ApiError && error.status === 404
          ? "Train pass not found."
          : "Could not load the train pass."}
      </p>
    );

  const worst = [...data.vehicles].sort((a, b) => rank(b.severity) - rank(a.severity))[0];
  const selected = data.vehicles.find((v) => v.id === selectedId) ?? worst;
  const critical = data.vehicles.filter((v) => v.severity === 4);
  const rows = attentionOnly ? data.vehicles.filter((v) => v.severity !== 1) : data.vehicles;
  const done = data.status === "complete";

  return (
    <div className="space-y-6">
      <Link to="/train-passes" className="text-sm text-sky-700 hover:underline">
        ← Train passes
      </Link>

      <section className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5">
        <div>
          <h1 className="text-2xl font-semibold">
            {data.train_no ? (
              <>
                Train <span className="font-mono">{data.train_no}</span>
              </>
            ) : (
              "Unscheduled / freight rake"
            )}
            <span className="ml-2 text-base font-normal text-slate-500">
              at {data.station_name} ({data.station_code})
            </span>
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            {new Date(data.started_at).toLocaleString("en-IN")} · {data.direction ?? "—"} line ·{" "}
            {data.avg_speed_kmph ?? "—"} km/h · {data.axle_count ?? "—"} axles ·{" "}
            <span className="font-mono">{data.external_ref}</span>
          </p>
        </div>
        <div className="flex flex-col items-end gap-1.5">
          <span data-testid="train-severity">
            <SeverityBadge level={data.severity} />
          </span>
          <span className="text-xs text-slate-500">
            {done
              ? `Inspected ${data.vehicles_inspected}/${data.vehicles.length} vehicles`
              : `${data.status} · ${data.vehicles_inspected}/${data.vehicles.length} inspected…`}
          </span>
        </div>
      </section>

      {critical.length > 0 && (
        <div role="alert" className="rounded-xl border-2 border-red-600 bg-red-50 p-4 text-red-900">
          <p className="font-semibold">
            {critical.length} critical vehicle{critical.length > 1 ? "s" : ""}: attend before the
            train runs on
          </p>
          <ul className="mt-1 text-sm">
            {critical.map((v) => (
              <li key={v.id}>
                <button
                  type="button"
                  className="hover:underline"
                  onClick={() => setSelectedId(v.id)}
                >
                  #{v.position} <span className="font-mono">{v.vehicle_no ?? "unknown"}</span>:{" "}
                  {v.summary_en}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold">Rake ({data.vehicles.length} vehicles)</h2>
          <ul className="flex flex-wrap gap-3 text-xs">
            {LEVELS.map((l) => (
              <li key={l} className="flex items-center gap-1.5">
                <span className={`inline-block size-3 rounded-sm ${SEVERITY[l].block}`} />
                {SEVERITY[l].label}: <b>{data.severity_counts[String(l)] ?? 0}</b>
              </li>
            ))}
          </ul>
        </div>
        <RakeStrip
          vehicles={data.vehicles}
          selectedId={selected?.id}
          onSelect={(v) => setSelectedId(v.id)}
        />
      </section>

      {selected && <VehiclePanel v={selected} />}

      <section className="rounded-xl border border-slate-200 bg-white">
        <div className="flex items-center justify-between px-5 py-3">
          <h2 className="font-semibold">Vehicles</h2>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input
              type="checkbox"
              checked={attentionOnly}
              onChange={(e) => setAttentionOnly(e.target.checked)}
            />
            Only vehicles needing attention
          </label>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-slate-100 text-left text-slate-600">
            <tr>
              <th className="px-4 py-2">#</th>
              <th className="px-4 py-2">Vehicle</th>
              <th className="px-4 py-2">Type</th>
              <th className="px-4 py-2">Severity</th>
              <th className="px-4 py-2">Coverage</th>
              <th className="px-4 py-2">Summary</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((v) => (
              <tr
                key={v.id}
                onClick={() => setSelectedId(v.id)}
                className={`cursor-pointer border-t border-slate-100 hover:bg-slate-50 ${v.id === selected?.id ? "bg-sky-50" : ""}`}
              >
                <td className="px-4 py-2">
                  <Link
                    to={`/vehicle-passes/${v.id}`}
                    className="text-sky-700 hover:underline"
                    onClick={(e) => e.stopPropagation()}
                  >
                    {v.position}
                  </Link>
                </td>
                <td className="px-4 py-2 font-mono">
                  {v.vehicle_no ?? "—"}
                  {v.id_flag && (
                    <span className="ml-1 text-xs text-sky-700" title={ID_FLAG[v.id_flag]}>
                      (?)
                    </span>
                  )}
                </td>
                <td className="px-4 py-2">{v.type_code ?? v.stock_type ?? "—"}</td>
                <td className="px-4 py-2">
                  {v.inspected ? <SeverityBadge level={v.severity} /> : "pending…"}
                </td>
                <td className="px-4 py-2">{v.coverage_pct != null ? `${v.coverage_pct}%` : "—"}</td>
                <td className="px-4 py-2 text-slate-600">{v.summary_en ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

/** Order for "worst first": critical, next station, not inspected, maintenance, fine. */
function rank(level: number) {
  return { 4: 5, 3: 4, 0: 3, 2: 2, 1: 1 }[level] ?? 0;
}

function VehiclePanel({ v }: { v: VehicleInTrain }) {
  return (
    <section
      aria-label="Selected vehicle"
      className={`grid gap-4 rounded-xl border-l-8 border-slate-200 bg-white p-5 md:grid-cols-[1fr_2fr] ${borderFor(v.severity)}`}
    >
      <div className="space-y-1 text-sm">
        <p className="text-lg font-semibold">
          #{v.position} <span className="font-mono">{v.vehicle_no ?? "unknown"}</span>
        </p>
        <p className="text-slate-600">
          {v.type_code ?? "—"} · {v.stock_type ?? "—"}
        </p>
        <p>
          Identified by: <b>{v.id_resolved_by ?? "—"}</b>
          {v.id_flag && <span className="ml-1 text-sky-700">({ID_FLAG[v.id_flag]})</span>}
        </p>
        <p>
          Coverage: <b>{v.coverage_pct ?? "—"}%</b> of {v.images} views · {v.findings} finding
          {v.findings === 1 ? "" : "s"} · review {v.review_status}
        </p>
      </div>
      <div className="space-y-2">
        {v.inspected ? <SeverityBadge level={v.severity} /> : <span>Inspection pending…</span>}
        <p>{v.summary_en}</p>
        <p lang="hi" className="text-slate-600">
          {v.summary_hi}
        </p>
        <Link
          to={`/vehicle-passes/${v.id}`}
          className="inline-block rounded-md bg-slate-800 px-3 py-1.5 text-sm text-white hover:bg-slate-700"
        >
          Open images &amp; findings →
        </Link>
      </div>
    </section>
  );
}

function borderFor(level: number) {
  return (
    { 4: "border-red-600", 3: "border-orange-500", 2: "border-yellow-400", 1: "border-emerald-500" }[
      level
    ] ?? "border-slate-300"
  );
}
