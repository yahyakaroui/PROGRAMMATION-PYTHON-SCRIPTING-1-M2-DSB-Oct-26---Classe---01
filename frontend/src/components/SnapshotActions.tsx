import { useState } from 'react';
import { ActivityIndicator, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { API_URL } from '../api/client';
import { useSnapshot } from '../state/SnapshotContext';
import { SwipeArea } from './SwipeArea';

export function SnapshotActions() {
  const { snapshot, job, busy, refreshing, error, statsError, online, resumable, refresh, run } = useSnapshot();
  const [details, setDetails] = useState(false);
  const loading = busy || refreshing;
  const weatherMissing = snapshot?.state === 'meteo_indisponible';
  const status = busy ? (job?.state === 'enrichissement_en_cours' ? 'Enrichissement météo…' : 'Collecte en cours…')
    : refreshing ? 'Chargement du relevé…' : error ? (online === false ? 'Connexion au serveur impossible' : 'Opération interrompue')
    : weatherMissing ? 'Météo indisponible' : snapshot?.weather_scope === 'postes_locaux' ? `Météo locale · ${snapshot.weather_count} postes` : snapshot ? 'Relevé chargé' : 'Créez votre premier relevé';
  return <SwipeArea style={styles.footer} testID="snapshot-actions">
    <View style={styles.row}>
      {loading && <ActivityIndicator size="small" color="#087c86" />}
      <Text accessibilityLiveRegion="polite" style={[styles.status, !!error && styles.error, weatherMissing && !error && styles.warning]}>{status}</Text>
      <Pressable accessibilityRole="button" accessibilityLabel="Afficher les détails techniques" onPress={() => setDetails(true)} style={styles.small}><Text style={styles.link}>Détails</Text></Pressable>
      {!!error && <Pressable accessibilityRole="button" disabled={loading} onPress={() => void refresh()} style={styles.small}><Text style={styles.link}>Reconnecter</Text></Pressable>}
    </View>
    <Pressable accessibilityRole="button" disabled={loading} onPress={() => void run()} style={[styles.button, loading && styles.disabled]}>
      <Text style={styles.buttonText}>{busy ? 'Opération en cours…' : resumable ? 'Reprendre le suivi' : 'Nouveau snapshot'}</Text>
    </Pressable>
    {weatherMissing && !resumable && <Pressable accessibilityRole="button" disabled={loading} onPress={() => void run(snapshot)} style={styles.retry}><Text style={styles.link}>Réessayer la météo du même relevé</Text></Pressable>}
    <Modal visible={details} transparent animationType="slide" onRequestClose={() => setDetails(false)}>
      <View style={styles.backdrop}><SafeAreaView style={styles.sheet} edges={['bottom']}>
        <ScrollView contentContainerStyle={styles.details}>
          <Text style={styles.heading}>État et connexion</Text>
          <Text selectable style={styles.detail}>{online ? 'Backend joignable' : 'Connexion à vérifier'} · {API_URL || 'Adresse non configurée'}</Text>
          {!!error && <Text selectable style={styles.error}>{error}</Text>}
          {!!statsError && <Text selectable style={styles.error}>Statistiques : {statsError}</Text>}
          {snapshot && <>
            <Text selectable style={styles.detail}>Snapshot : {snapshot.id}</Text>
            <Text style={styles.detail}>{snapshot.located_count}/{snapshot.velib_count} stations géolocalisées · {snapshot.weather_count} postes météo · rayon {snapshot.rayon_km} km</Text>
            <Text selectable style={styles.detail}>{snapshot.message}</Text>
            {snapshot.weather_http_status != null && <Text selectable style={styles.detail}>Météo HTTP {snapshot.weather_http_status} · {snapshot.weather_error_code}{snapshot.weather_gateway_code ? ` · code ${snapshot.weather_gateway_code}` : ''}</Text>}
          </>}
          <Pressable accessibilityRole="button" disabled={loading} onPress={() => { setDetails(false); void refresh(); }} style={styles.retry}><Text style={styles.link}>Vérifier la connexion / charger le dernier résultat</Text></Pressable>
          {weatherMissing && !resumable && <Pressable accessibilityRole="button" disabled={loading} onPress={() => { setDetails(false); void run(snapshot); }} style={styles.retry}><Text style={styles.link}>Réessayer la météo du même relevé</Text></Pressable>}
          <Pressable accessibilityRole="button" onPress={() => setDetails(false)} style={styles.button}><Text style={styles.buttonText}>Fermer les détails</Text></Pressable>
        </ScrollView>
      </SafeAreaView></View>
    </Modal>
  </SwipeArea>;
}
const styles = StyleSheet.create({
  footer: { paddingHorizontal: 16, paddingTop: 4, paddingBottom: 8, backgroundColor: '#fff', borderTopWidth: 1, borderTopColor: '#e1e9e7', gap: 4 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 7 }, status: { flex: 1, fontSize: 12, color: '#45636a' },
  small: { minHeight: 40, justifyContent: 'center', paddingHorizontal: 4 }, link: { fontSize: 12, fontWeight: '700', color: '#08707a', textAlign: 'center' },
  button: { minHeight: 46, padding: 12, borderRadius: 13, backgroundColor: '#087c86', alignItems: 'center', justifyContent: 'center' },
  buttonText: { color: '#fff', fontSize: 15, fontWeight: '700' }, disabled: { opacity: 0.5 }, retry: { minHeight: 40, justifyContent: 'center', paddingVertical: 6 },
  error: { color: '#a12b39', fontSize: 12 }, warning: { color: '#80520b' }, backdrop: { flex: 1, justifyContent: 'flex-end', backgroundColor: '#0006' },
  sheet: { maxHeight: '80%', backgroundColor: '#fff', borderTopLeftRadius: 22, borderTopRightRadius: 22 }, details: { padding: 22, gap: 14 },
  heading: { color: '#123b42', fontSize: 21, fontWeight: '800' }, detail: { color: '#45636a', fontSize: 13, lineHeight: 20 },
});
