export type DataSource = { id: string; name: string; url: string; purpose: string };

export type Health = {
  status: string;
  service: string;
  upstream: "not_checked" | string;
};

export type CADApproach = {
  des?: string | null;
  cd?: string | null;
  dist?: number | null;
  v_rel?: number | null;
  body?: string | null;
  orbit_id?: string | null;
  class_?: string | null;
};

export type CADResponse = {
  count: number;
  fields: string[];
  close_approaches: CADApproach[];
  api_version: string;
  request_timestamp: string;
  request_params: Record<string, unknown>;
};

export type SBDBObject = {
  spkid?: string | null; pdes?: string | null; name?: string | null; fullname?: string | null; full_name?: string | null;
  neo?: boolean | null; pha?: boolean | null; dtype?: string | null;
  orbit?: {
    a?: number | null; e?: number | null; q?: number | null; i?: number | null;
    om?: number | null; w?: number | null; ma?: number | null; n?: number | null;
    per?: number | null; moid?: number | null; epoch?: number | null; epoch_cal?: string | null;
    class?: string | null; class_?: string | null;
  } | null;
  phys_par?: { h?: number | null; diam?: number | null; diam_sigma?: number | null; albedo?: number | null } | null;
  close_approach?: CADApproach[];
};
export type SBDBResponse = {
  object?: SBDBObject | null; api_version: string;
  request_timestamp: string; request_params: Record<string, unknown>;
};

const API_BASE = import.meta.env.VITE_NEO_API_URL ?? "";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw new Error(`API request failed (${response.status})`);
  return response.json() as Promise<T>;
}

export const neoApi = {
  health: () => request<Health>("/api/v1/health"),
  sources: () => request<Array<{ id: string; name: string; url: string; purpose: string }>>("/api/v1/sources"),
  approaches: (query = "?limit=100") => request<CADResponse>(`/api/v1/approaches${query}`),
  object: (designation: string) => request<SBDBResponse>(`/api/v1/objects/${encodeURIComponent(designation)}`),
};