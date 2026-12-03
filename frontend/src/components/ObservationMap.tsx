import { useEffect, useMemo, useRef } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { WebView } from 'react-native-webview';
import { API_URL, Snapshot } from '../api/client';
import { isMapNavigationAllowed } from '../utils/mapNavigation';

interface Props {
  snapshot: Snapshot | null;
  meteo: boolean;
  velib: boolean;
  area: 'france' | 'paris';
  refreshToken: number;
  onError: (message: string) => void;
}

export function ObservationMap({ snapshot, meteo, velib, area, refreshToken, onError }: Props) {
  const ref = useRef<WebView<object>>(null);
  const source = useMemo(() => ({ uri: API_URL + (snapshot?.map_url ?? '/map') + `?revision=${encodeURIComponent(snapshot?.enriched_at ?? '')}&refresh=${refreshToken}` }), [snapshot?.map_url, snapshot?.enriched_at, refreshToken]);
  function synchronize() {
    ref.current?.injectJavaScript(`if(window.setLayers)window.setLayers(${meteo},${velib});if(window.focusArea)window.focusArea('${area}');true;`);
  }
  useEffect(() => { ref.current?.injectJavaScript(`if(window.setLayers)window.setLayers(${meteo},${velib});true;`); }, [meteo, velib]);
  useEffect(() => { ref.current?.injectJavaScript(`if(window.focusArea)window.focusArea('${area}');true;`); }, [area]);
  if (!API_URL) return <View style={styles.empty}><Text style={styles.title}>La France, poste par poste</Text><Text style={styles.text}>Configurez EXPO_PUBLIC_API_URL avec l’adresse IP locale de votre PC pour charger la carte.</Text></View>;
  return <WebView<object> ref={ref} source={source} style={styles.map} javaScriptEnabled startInLoadingState
    renderLoading={() => <View style={styles.loading}><ActivityIndicator color="#087c86" /><Text style={styles.text}>Chargement de la carte…</Text></View>}
    renderError={() => <View style={styles.empty}><Text style={styles.title}>Carte inaccessible</Text><Text style={styles.text}>Utilisez « Reconnecter » ou consultez « Détails » pour vérifier la connexion au serveur.</Text></View>}
    onLoadEnd={synchronize}
    onError={() => onError('Carte inaccessible. Vérifiez la connexion au backend.')}
    onHttpError={() => onError('La page de carte est indisponible. Rechargez les données.')}
    onMessage={event => {
      try {
        const message = JSON.parse(event.nativeEvent.data);
        if (message.type === 'error') onError(message.message);
        if (message.type === 'ready') synchronize();
      } catch { onError('Message de carte invalide. Rechargez les données.'); }
    }}
    onShouldStartLoadWithRequest={request => isMapNavigationAllowed(request.url, API_URL)} />;
}

const styles = StyleSheet.create({
  map: { flex: 1, backgroundColor: '#e8f0f3' },
  loading: { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0, justifyContent: 'center', alignItems: 'center', gap: 12, backgroundColor: '#e8f0f3' },
  empty: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 32, backgroundColor: '#e8f0f3' },
  title: { fontSize: 24, fontWeight: '700', color: '#123b42', marginBottom: 14, textAlign: 'center' },
  text: { color: '#45636a', textAlign: 'center', lineHeight: 23 },
});
