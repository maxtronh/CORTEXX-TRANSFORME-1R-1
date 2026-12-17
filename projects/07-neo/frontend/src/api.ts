export type DataSource = { id: string; name: string; url: string; purpose: string };

export type Health = { status: string; service: string; upstream: "not_checked" | string };
export type CADApproach = {
  des?: string | null; cd?: string | null; dist?: number | null; v_rel?: number | null;
  body?: string | null; orbit_id?: string | null; class_?: string | null;
};
export type CADResponse = {
  count: number; fields: string[]; close_approaches: CADApproach[];
  api_version: string; request_timestamp: string; request_params: Record<string, unknown>;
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
export type SBDBResponse = { object?: SBDBObject | null; api_version: string; request_timestamp: string; request_params: Record<string, unknown> };
export type StoredNEOObject = { spkid:string; designation:string|null; name:string|null; is_neo:boolean|null; is_pha:boolean|null; orbit_class:string|null; source_version:string|null; fetched_at:string; };
export type StoredApproach = { designation:string|null; spkid:string; date:string; body:string; distance_au:number|null; distance_min_au:number|null; distance_max_au:number|null; relative_velocity_km_s:number|null; time_uncertainty:string|null; source_version:string|null; fetched_at:string; };
export type IngestionRun = { id:number; source_id:number; status:string; started_at:string; finished_at:string|null; records_seen:number; records_written:number; error_summary:string|null; request_params:Record<string,unknown>; };
export type PageResult<T> = { items:T[]; total:number; limit:number; offset:number };
export type ObjectSearch = { q?:string; orbit_class?:string; is_neo?:boolean; is_pha?:boolean; limit?:number; offset?:number; sort_by?:"fetched_at"|"designation"|"name"|"spkid"; order?:"asc"|"desc" };
export type ApproachSearch = { q?:string; designation?:string; body?:string; limit?:number; offset?:number; sort_by?:"date"|"distance"|"velocity"; order?:"asc"|"desc" };

const API_BASE = import.meta.env.VITE_NEO_API_URL ?? "";
const RETRYABLE = new Set([429, 502, 503, 504]);

async function request<T>(path: string): Promise<T> {
  let lastError: Error = new Error("Request failed");
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      const response = await fetch(`${API_BASE}${path}`);
      if (!response.ok) {
        let detail = "";
        try {
          const payload = await response.json() as { detail?: string | { message?: string } };
          detail = typeof payload.detail === "string" ? payload.detail : payload.detail?.message ?? "";
        } catch { /* non-JSON error response */ }
        lastError = new Error(detail || `API request failed (${response.status})`);
        if (!RETRYABLE.has(response.status) || attempt === 1) throw lastError;
      } else {
        return await response.json() as T;
      }
    } catch (error) {
      lastError = error instanceof Error ? error : new Error("Network request failed");
      if (attempt === 1 || (error instanceof Error && /API request failed|unauthorized|not configured|invalid/i.test(error.message))) throw lastError;
    }
    await new Promise((resolve) => window.setTimeout(resolve, 250 * (attempt + 1)));
  }
  throw lastError;
}

function params(values: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  return search.toString();
}

export const neoApi = {
  health: () => request<Health>("/api/v1/health"),
  sources: () => request<Array<{ id: string; name: string; url: string; purpose: string }>>("/api/v1/sources"),
  approaches: (query = "?limit=100") => request<CADResponse>(`/api/v1/approaches${query}`),
  object: (designation: string) => request<SBDBResponse>(`/api/v1/objects/${encodeURIComponent(designation)}`),
  storedObjects: (limit = 100) => request<StoredNEOObject[]>(`/api/v1/database/objects?limit=${limit}`),
  storedApproaches: (limit = 100) => request<StoredApproach[]>(`/api/v1/database/approaches?limit=${limit}`),
  ingestionRuns: (limit = 50) => request<IngestionRun[]>(`/api/v1/database/ingestion-runs?limit=${limit}`),
  searchStoredObjects: (query: ObjectSearch) => request<PageResult<StoredNEOObject>>(`/api/v1/database/objects/search?${params(query)}`),
  searchStoredApproaches: (query: ApproachSearch) => request<PageResult<StoredApproach>>(`/api/v1/database/approaches/search?${params(query)}`),
};
