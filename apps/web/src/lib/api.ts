// Typed API client. Types come from the API's OpenAPI document:
//   make api-types   (dumps packages/contracts/openapi.json, then runs `pnpm gen:api`)
// Never edit api-types.ts by hand; CI fails if it drifts from the API.

import type { components, paths } from "./api-types";

type Schemas = components["schemas"];
export type SystemInfo = Schemas["SystemInfo"];
export type Health = Schemas["HealthOut"];
export type MvisSite = Schemas["MvisSiteOut"];
export type TrainPass = Schemas["TrainPassOut"];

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
  path: Route<P>,
  params?: Record<string, string | number>,
): Promise<JsonOf<P>> {
  const qs = params
    ? "?" + new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]))
    : "";
  const res = await fetch(`/api/v1${path}${qs}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} — ${path}`);
  return res.json() as Promise<JsonOf<P>>;
}

export const api = {
  systemInfo: () => get<"/api/v1/system/info">("/system/info"),
  health: () => get<"/api/v1/health">("/health"),
  sites: () => get<"/api/v1/sites">("/sites"),
  trainPasses: (limit = 50) => get<"/api/v1/train-passes">("/train-passes", { limit }),
};
