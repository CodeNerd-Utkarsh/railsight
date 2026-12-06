// Typed API client. Types come from the API's OpenAPI document:
//   make api-types   (dumps packages/contracts/openapi.json, then runs `pnpm gen:api`)
// Never edit api-types.ts by hand; CI fails if it drifts from the API.

import type { components, paths } from "./api-types";

type Schemas = components["schemas"];
export type SystemInfo = Schemas["SystemInfo"];
export type Health = Schemas["HealthOut"];
export type MvisSite = Schemas["MvisSiteOut"];
export type TrainPass = Schemas["TrainPassOut"];
export type TrainPassDetail = Schemas["TrainPassDetailOut"];
export type VehicleInTrain = Schemas["VehicleInTrainOut"];
export type VehiclePassDetail = Schemas["VehiclePassDetailOut"];
export type Finding = Schemas["FindingOut"];
export type CapturedImage = Schemas["ImageOut"];

type GetPath = {
  [P in keyof paths]: paths[P] extends { get: unknown } ? P : never;
}[keyof paths];

type JsonOf<P extends GetPath> = paths[P]["get"] extends {
  responses: { 200: { content: { "application/json": infer T } } };
}
  ? T
  : never;

/** Strip the /api/v1 prefix the client adds itself. */
type Route<P extends string> = P extends `/api/v1${infer R}` ? R : never;

async function get<P extends GetPath>(
  route: Route<P>,
  opts: { path?: Record<string, string>; query?: Record<string, string | number> } = {},
): Promise<JsonOf<P>> {
  const url = (route as string).replace(/\{(\w+)\}/g, (_, k: string) => {
    const v = opts.path?.[k];
    if (v === undefined) throw new Error(`missing path parameter ${k}`);
    return encodeURIComponent(v);
  });
  const qs = opts.query
    ? "?" + new URLSearchParams(Object.entries(opts.query).map(([k, v]) => [k, String(v)]))
    : "";
  const res = await fetch(`/api/v1${url}${qs}`);
  if (!res.ok) throw new ApiError(res.status, `${res.status} ${res.statusText} — ${url}`);
  return res.json() as Promise<JsonOf<P>>;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export const api = {
  systemInfo: () => get<"/api/v1/system/info">("/system/info"),
  health: () => get<"/api/v1/health">("/health"),
  sites: () => get<"/api/v1/sites">("/sites"),
  trainPasses: (limit = 50) =>
    get<"/api/v1/train-passes">("/train-passes", { query: { limit } }),
  trainPass: (id: string) =>
    get<"/api/v1/train-passes/{train_pass_id}">("/train-passes/{train_pass_id}", {
      path: { train_pass_id: id },
    }),
  vehiclePass: (id: string) =>
    get<"/api/v1/vehicle-passes/{vehicle_pass_id}">("/vehicle-passes/{vehicle_pass_id}", {
      path: { vehicle_pass_id: id },
    }),
};
