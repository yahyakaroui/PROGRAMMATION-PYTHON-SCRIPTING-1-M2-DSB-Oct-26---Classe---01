import Constants from 'expo-constants';
import { Platform } from 'react-native';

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
  weather_gateway_code: string | null;
  weather_scope?: 'national' | 'postes_locaux' | null;
  map_url: string;
}
export interface Job { id: string; state: State; snapshot_id: string | null; message: string }
export interface CapacityPoint {
  stationcode: string;
  name: string;
  capacity: number;
  numbikesavailable: number;
}
export interface TemperaturePoint extends CapacityPoint {
  temperature_c: number;
  fill_rate_pct: number;
  meteo_station_id: string;
  meteo_station_nom: string;
}
export interface SnapshotStats {
  snapshot_id: string;
  collected_at: string;
  enriched_at: string;
  station_count: number;
  known_availability_count: number;
  unknown_availability_count: number;
  available_bikes: number | null;
  empty_count: number;
  empty_share_pct: number | null;
  weather_matched_count: number;
  rain_groups: { label: string; station_count: number; empty_count: number; empty_share_pct: number | null }[];
  temperature_bins: { label: string; station_count: number; mean_bikes: number | null }[];
  capacity_points: CapacityPoint[];
  temperature_points: TemperaturePoint[];
  temperature_weather_station_count: number;
}

// Valeur publique : adresse du PC uniquement, jamais la clé Météo-France.
function resolveApiUrl(): string {
  const configured = (process.env.EXPO_PUBLIC_API_URL ?? '').trim();
  // Une URL explicite reste possible pour un backend distant ou un autre port.
  if (configured && configured !== 'auto') return configured.replace(/\/+$/, '');
  const hostUri = Platform.OS === 'web' && typeof window !== 'undefined'
    ? window.location.host
    : Constants.expoConfig?.hostUri;
  if (!hostUri) return '';
  try {
    const url = new URL(`http://${hostUri}`);
    url.port = '8000';
    return url.origin;
  } catch { return ''; }
}

export const API_URL = resolveApiUrl();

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
export const getStats = (id: string) => request<SnapshotStats>(`/snapshots/${encodeURIComponent(id)}/stats`);
export const getJob = (id: string) => request<Job>(`/jobs/${encodeURIComponent(id)}`);
export function startSnapshot(key: string, snapshot?: Snapshot) {
  const path = snapshot ? `/snapshots/${encodeURIComponent(snapshot.id)}/enrich` : '/snapshots';
  return request<Job>(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify({rayon_km: snapshot?.rayon_km ?? 10}) });
}
