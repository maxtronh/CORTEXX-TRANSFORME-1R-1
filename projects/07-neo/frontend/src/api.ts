export type Health = {
  status: string;
  service: string;
  upstream: "not_checked" | string;
};

export type CloseApproach = {
  designation?: string;
  date?: string;
  distance_au?: number | null;
  velocity_km_s?: number | null;
  body?: string;
};

const API_BASE = import.meta.env.VITE_NEO_API_URL ?? "";

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw new Error(`API request failed (${response.status})`);
  return response.json() as Promise<T>;
}

export const neoApi = {
  health: () => request<Health>("/api/v1/health"),
  sources: () => request<Array<{ id: string; name: string; documentation_url: string }>>("/api/v1/sources"),
  approaches: (query = "") => request<unknown>(`/api/v1/approaches${query}`),
};