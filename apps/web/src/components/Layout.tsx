import { useQuery } from "@tanstack/react-query";
import { NavLink, Outlet } from "react-router";

import { api } from "../lib/api";
import { useActingUser } from "../lib/useActingUser";
import { MockBanner } from "./MockBanner";

const nav = [
  { to: "/", label: "Overview" },
  { to: "/train-passes", label: "Train passes" },
  { to: "/sites", label: "MVIS sites" },
];

export function Layout() {
  const { data: info } = useQuery({ queryKey: ["system-info"], queryFn: api.systemInfo });
  const { data: users } = useQuery({ queryKey: ["users"], queryFn: api.users });
  const [userId, setUserId] = useActingUser();

  return (
    <div className="min-h-screen">
      {info?.data_origin === "mock" && <MockBanner />}
      <header className="bg-slate-900 text-slate-100">
        <div className="mx-auto flex max-w-7xl items-center gap-8 px-6 py-3">
          <span className="text-lg font-bold tracking-tight">
            Rail<span className="text-sky-400">Sight</span>
          </span>
          <nav className="flex gap-1">
            {nav.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.to === "/"}
                className={({ isActive }) =>
                  `rounded-md px-3 py-1.5 text-sm ${isActive ? "bg-slate-700 text-white" : "text-slate-300 hover:bg-slate-800"}`
                }
              >
                {n.label}
              </NavLink>
            ))}
          </nav>
          <label className="ml-auto flex items-center gap-2 text-xs text-slate-400">
            Acting as
            <select
              value={userId ?? ""}
              onChange={(e) => setUserId(e.target.value)}
              className="rounded bg-slate-800 px-2 py-1 text-slate-100"
              aria-label="Acting as user"
            >
              <option value="" disabled>
                choose a user…
              </option>
              {users?.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name} ({u.designation})
                </option>
              ))}
            </select>
          </label>
          <span className="text-xs text-slate-400">
            {info ? `v${info.version} · ${info.env}` : "connecting…"}
          </span>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-6 py-8">
        <Outlet />
      </main>
    </div>
  );
}
