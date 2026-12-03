import { useEffect, useMemo, useRef } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { API_URL, Snapshot } from '../api/client';

/** Aperçu web du même document Leaflet ; le téléphone utilise la WebView native. */
export function ObservationMap({ snapshot, meteo, velib, area, refreshToken, onError }: {
  snapshot: Snapshot | null; meteo: boolean; velib: boolean; area: 'france' | 'paris'; refreshToken: number; onError: (message: string) => void;
}) {
  const ref = useRef<HTMLIFrameElement>(null);
  const src = useMemo(() => API_URL + (snapshot?.map_url ?? '/map') + `?revision=${encodeURIComponent(snapshot?.enriched_at ?? '')}&refresh=${refreshToken}`, [snapshot?.map_url, snapshot?.enriched_at, refreshToken]);
  function synchronize() {
    if (API_URL) ref.current?.contentWindow?.postMessage({ type: 'velib-controls', meteo, velib, area }, new URL(API_URL).origin);
  }
  useEffect(() => {
    if (API_URL) ref.current?.contentWindow?.postMessage({ type: 'velib-controls', meteo, velib, area }, new URL(API_URL).origin);
  }, [meteo, velib, area]);
  if (!API_URL) return <View style={styles.empty}><Text>Configurez EXPO_PUBLIC_API_URL avec l’adresse du PC.</Text></View>;
  return <iframe ref={ref} title="Carte Vélib’ et météo" src={src} onLoad={synchronize} onError={() => onError('Carte inaccessible. Vérifiez la connexion au backend.')} style={{ flex: 1, width: '100%', minHeight: 0, border: 0 }} />;
}
const styles = StyleSheet.create({ empty: { flex: 1, padding: 24 } });
