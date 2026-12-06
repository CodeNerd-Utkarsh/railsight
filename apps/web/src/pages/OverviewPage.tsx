import { useQuery } from "@tanstack/react-query";

import { SeverityBadge } from "../components/SeverityBadge";
import { api } from "../lib/api";

export function OverviewPage() {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15_000 });
  const info = useQuery({ queryKey: ["system-info"], queryFn: api.systemInfo });
  const sites = useQuery({ queryKey: ["sites"], queryFn: api.sites });
  const passes = useQuery({ queryKey: ["train-passes"], queryFn: () => api.trainPasses() });

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Overview</h1>
        <p className="text-sm text-slate-500">
          AI visual inspection of running gear &amp; underframe — Indian Railways / DFCCIL
        </p>
      </div>

      <section className="grid gap-4 sm:grid-cols-3">
        <Stat
          label="API & database"
          value={health.isError ? "Unreachable" : (health.data?.status ?? "…")}
          hint={health.data ? `database: ${health.data.database}` : undefined}
        />
        <Stat label="MVIS sites" value={sites.data?.length ?? "…"} />
        <Stat label="Train passes" value={passes.data?.length ?? "…"} />
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="mb-3 font-medium">Adapters (mock ↔ live by configuration)</h2>
        <div className="flex flex-wrap gap-2">
          {info.data &&
            Object.entries(info.data.adapters).map(([port, mode]) => (
              <span
                key={port}
                className={`rounded-md border px-2.5 py-1 font-mono text-xs ${mode === "mock" ? "border-amber-300 bg-amber-50 text-amber-900" : "border-emerald-300 bg-emerald-50 text-emerald-900"}`}
              >
                {port}: {mode}
              </span>
            ))}
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="mb-3 font-medium">Severity scale</h2>
        <div className="flex flex-wrap gap-2">
          {[0, 1, 2, 3, 4].map((l) => (
            <SeverityBadge key={l} level={l} />
          ))}
        </div>
      </section>
    </div>
  );
}

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="text-sm text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold capitalize">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-400">{hint}</div>}
    </div>
  );
}
