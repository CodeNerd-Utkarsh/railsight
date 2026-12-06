// Thin typed API client. Will be replaced by types generated from the FastAPI OpenAPI schema
// (openapi-typescript) once the API surface grows.

export type SystemInfo = {
  app: string;
  version: string;
  env: string;
  data_origin: "mock" | "live";
  adapters: Record<string, "mock" | "live">;
};

export type Health = { status: "ok" | "degraded"; database: string };

export type MvisSite = {
  id: string;
  station_code: string;
  station_name: string;
  division_code: string;
  section: string | null;
  health_status: string;
  data_origin: string;
};

export type TrainPass = {
  id: string;
  external_ref: string;
  site_id: string;
  train_no: string | null;
  direction: string | null;
  started_at: string;
  avg_speed_kmph: number | null;
  axle_count: number | null;
  vehicle_count: number | null;
  severity: number;
  status: string;
  data_origin: string;
};

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`/api/v1${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} — ${path}`);
  return res.json() as Promise<T>;
}

export const api = {
  systemInfo: () => get<SystemInfo>("/system/info"),
  health: () => get<Health>("/health"),
  sites: () => get<MvisSite[]>("/sites"),
  trainPasses: () => get<TrainPass[]>("/train-passes"),
};
