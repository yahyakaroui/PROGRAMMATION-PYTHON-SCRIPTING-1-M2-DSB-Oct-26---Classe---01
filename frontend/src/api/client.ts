export type State = 'collecte_en_cours' | 'enrichissement_en_cours' | 'termine' | 'meteo_indisponible' | 'erreur';
export interface Snapshot {
  id: string;
  state: State;
  collected_at: string;
  enriched_at: string;
  weather_hours: string[];
  rayon_km: number;
  velib_count: number;
  located_count: number;
  matched_count: number;
  unmatched_count: number;
  weather_count: number;
  weather_located_count: number;
  message: string;
  weather_error_code: string | null;
  weather_http_status: number | null;
  map_url: string;
}
export interface Job { id: string; state: State; snapshot_id: string | null; message: string }

// Valeur publique : adresse du PC uniquement, jamais la clé Météo-France.
export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? '').replace(/\/+$/, '');

export class ApiError extends Error {
  constructor(message: string, public status?: number) { super(message); }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (!API_URL) throw new ApiError('Configurez EXPO_PUBLIC_API_URL avec l’adresse IP locale du PC, puis redémarrez Expo.');
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(API_URL + path, { ...init, signal: controller.signal });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new ApiError(typeof body.detail === 'string' ? body.detail : `Erreur API HTTP ${response.status}`, response.status);
    }
    return await response.json() as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(`Backend inaccessible (${API_URL}). Vérifiez /health, le Wi-Fi et le pare-feu Windows.`);
  } finally { clearTimeout(timeout); }
}

export const health = () => request<{ status: string }>('/health');
export const latest = () => request<Snapshot>('/snapshots/latest');
export const getSnapshot = (id: string) => request<Snapshot>(`/snapshots/${encodeURIComponent(id)}`);
export const getJob = (id: string) => request<Job>(`/jobs/${encodeURIComponent(id)}`);
export function startSnapshot(key: string, snapshot?: Snapshot) {
  const path = snapshot ? `/snapshots/${encodeURIComponent(snapshot.id)}/enrich` : '/snapshots';
  return request<Job>(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify({rayon_km: snapshot?.rayon_km ?? 10}) });
}
