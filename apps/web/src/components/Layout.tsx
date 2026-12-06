import { useQuery } from "@tanstack/react-query";
import { NavLink, Outlet } from "react-router";

import { api } from "../lib/api";
import { MockBanner } from "./MockBanner";

const nav = [
  { to: "/", label: "Overview" },
  { to: "/train-passes", label: "Train passes" },
  { to: "/sites", label: "MVIS sites" },
];

export function Layout() {
  const { data: info } = useQuery({ queryKey: ["system-info"], queryFn: api.systemInfo });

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
          <span className="ml-auto text-xs text-slate-400">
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
