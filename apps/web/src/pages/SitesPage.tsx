import { useQuery } from "@tanstack/react-query";

import { api } from "../lib/api";

export function SitesPage() {
  const { data, isLoading, isError } = useQuery({ queryKey: ["sites"], queryFn: api.sites });

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">MVIS sites</h1>
      {isLoading && <p className="text-slate-500">Loading…</p>}
      {isError && <p className="text-red-600">Could not load sites.</p>}
      {data && (
        <table className="w-full overflow-hidden rounded-xl border border-slate-200 bg-white text-sm">
          <thead className="bg-slate-100 text-left text-slate-600">
            <tr>
              <th className="px-4 py-2">Site</th>
              <th className="px-4 py-2">Station</th>
              <th className="px-4 py-2">Division</th>
              <th className="px-4 py-2">Section</th>
              <th className="px-4 py-2">Health</th>
            </tr>
          </thead>
          <tbody>
            {data.map((s) => (
              <tr key={s.id} className="border-t border-slate-100">
                <td className="px-4 py-2 font-mono">{s.id}</td>
                <td className="px-4 py-2">
                  {s.station_name} <span className="text-slate-400">({s.station_code})</span>
                </td>
                <td className="px-4 py-2">{s.division_code}</td>
                <td className="px-4 py-2">{s.section ?? "—"}</td>
                <td className="px-4 py-2">{s.health_status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
