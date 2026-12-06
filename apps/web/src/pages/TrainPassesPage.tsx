import { useQuery } from "@tanstack/react-query";

import { Link } from "react-router";

import { SeverityBadge } from "../components/SeverityBadge";
import { api } from "../lib/api";

export function TrainPassesPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["train-passes"],
    queryFn: () => api.trainPasses(),
    refetchInterval: (q) =>
      q.state.data?.some((t) => t.status !== "complete" && t.status !== "failed") ? 3000 : false,
  });

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Train passes</h1>
      {isLoading && <p className="text-slate-500">Loading…</p>}
      {isError && <p className="text-red-600">Could not load train passes.</p>}
      {data && data.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="font-medium">No trains inspected yet</p>
          <p className="mt-1 text-sm text-slate-500">
            Train passes arrive through the ingestion API — run <code>make simulate</code>
            to send a mock LHB or BOXNHL rake.
          </p>
        </div>
      )}
      {data && data.length > 0 && (
        <table className="w-full overflow-hidden rounded-xl border border-slate-200 bg-white text-sm">
          <thead className="bg-slate-100 text-left text-slate-600">
            <tr>
              <th className="px-4 py-2">Time</th>
              <th className="px-4 py-2">Train</th>
              <th className="px-4 py-2">Site</th>
              <th className="px-4 py-2">Vehicles</th>
              <th className="px-4 py-2">Status</th>
              <th className="px-4 py-2">Severity</th>
            </tr>
          </thead>
          <tbody>
            {data.map((t) => (
              <tr key={t.id} className="border-t border-slate-100">
                <td className="px-4 py-2">{new Date(t.started_at).toLocaleString("en-IN")}</td>
                <td className="px-4 py-2 font-mono">
                  <Link to={`/train-passes/${t.id}`} className="text-sky-700 hover:underline">
                    {t.train_no ?? t.external_ref}
                  </Link>
                </td>
                <td className="px-4 py-2 font-mono">{t.site_id}</td>
                <td className="px-4 py-2">{t.vehicle_count ?? "—"}</td>
                <td className="px-4 py-2">{t.status}</td>
                <td className="px-4 py-2">
                  <SeverityBadge level={t.severity} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
