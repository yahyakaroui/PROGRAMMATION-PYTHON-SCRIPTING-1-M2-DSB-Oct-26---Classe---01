import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, AppState, Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { API_URL, ApiError, Job, Snapshot, getJob, getSnapshot, health, latest, startSnapshot } from '../api/client';
import { ObservationMap } from '../components/ObservationMap';

const labels = { collecte_en_cours: 'Collecte Vélib’ en cours…', enrichissement_en_cours: 'Enrichissement météo en cours…', termine: 'Terminé', meteo_indisponible: 'Météo indisponible', erreur: 'Erreur' };

export function MainScreen() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [online, setOnline] = useState(false);
  const [meteo, setMeteo] = useState(true);
  const [velib, setVelib] = useState(true);
  const [area, setArea] = useState<'france' | 'paris'>('france');
  const [mapRefresh, setMapRefresh] = useState(0);
  const [resumable, setResumable] = useState(false);
  const locked = useRef(false);
  const alive = useRef(true);
  const pending = useRef<string | null>(null);
  const requestKey = useRef<string | null>(null);
  const retryTarget = useRef<Snapshot | undefined>(undefined);

  const refresh = useCallback(async () => {
    setError('');
    try {
      await health(); setOnline(true);
      setMapRefresh(value => value + 1);
      try { setSnapshot(await latest()); }
      catch (e) { if (!(e instanceof ApiError && e.status === 404)) throw e; }
    } catch (e) { setOnline(false); setError((e as Error).message); }
  }, []);

  const follow = useCallback(async (id: string) => {
    pending.current = id;
    while (alive.current) {
      const next = await getJob(id);
      if (!alive.current) return;
      setJob(next);
      if (next.state === 'termine' || next.state === 'meteo_indisponible' || next.state === 'erreur') {
        pending.current = null;
        requestKey.current = null;
        if (next.state === 'erreur') throw new Error(next.message);
        if (next.snapshot_id) setSnapshot(await getSnapshot(next.snapshot_id));
        return;
      }
      await new Promise(resolve => setTimeout(resolve, 1500));
    }
  }, []);

  const run = useCallback(async (retry?: Snapshot) => {
    if (locked.current) return;
    locked.current = true; setBusy(true); setError('');
    try {
      await health(); setOnline(true);
      if (!pending.current) {
        // Réutiliser la clé après une réponse perdue : pas de deuxième collecte.
        if (!requestKey.current) {
          requestKey.current = `mobile-${Date.now()}-${Math.random().toString(36).slice(2)}`;
          retryTarget.current = retry;
        }
        const next = await startSnapshot(requestKey.current, retryTarget.current);
        setJob(next); pending.current = next.id;
      }
      await follow(pending.current);
    } catch (e) {
      if (alive.current) setError((e as Error).message);
      if (e instanceof ApiError && e.status === undefined) setOnline(false);
      if (e instanceof ApiError && e.status === 404) { pending.current = null; requestKey.current = null; }
    } finally {
      locked.current = false;
      if (alive.current) {
        setBusy(false);
        setResumable(Boolean(pending.current || requestKey.current));
      }
    }
  }, [follow]);

  useEffect(() => {
    alive.current = true;
    const timer = setTimeout(() => { void refresh(); }, 0);
    const listener = AppState.addEventListener('change', state => { if (state === 'active' && !locked.current) { if (pending.current) void run(); else void refresh(); } });
    return () => { alive.current = false; clearTimeout(timer); listener.remove(); };
  }, [refresh, run]);

  const date = snapshot ? new Date(snapshot.collected_at).toLocaleString('fr-FR') : 'Aucun relevé chargé';
  return <SafeAreaView style={styles.page} edges={['top', 'bottom']}>
    <View style={styles.header}><Text style={styles.eyebrow}>GRAND PARIS · OBSERVATIONS NATIONALES</Text><Text style={styles.title}>L’Alerte Vélib’</Text>
      <Text style={styles.date}>Données visibles : {date}</Text></View>
    <View style={styles.toolbar}>
      <View style={styles.toggle}><Text>Météo</Text><Switch accessibilityLabel="Couche Météo" value={meteo} onValueChange={setMeteo} trackColor={{true:'#087c86'}} /></View>
      <View style={styles.toggle}><Text>Vélib’</Text><Switch accessibilityLabel="Couche Vélib’" value={velib} onValueChange={setVelib} trackColor={{true:'#087c86'}} /></View>
      <Pressable onPress={() => setArea(area === 'france' ? 'paris' : 'france')} style={styles.small}><Text style={styles.link}>{area === 'france' ? 'Grand Paris' : 'France'}</Text></Pressable>
    </View>
    <ObservationMap snapshot={snapshot} meteo={meteo} velib={velib} area={area} refreshToken={mapRefresh} onError={setError} />
    <ScrollView style={styles.panel} contentContainerStyle={{padding:16, gap:10}}>
      {busy && <View style={styles.progress}><ActivityIndicator color="#087c86" /><Text>{job ? labels[job.state] : 'Connexion au backend…'}</Text></View>}
      {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
      {snapshot && <>
        <Text style={styles.summary}>{snapshot.weather_count} postes météo · {snapshot.located_count}/{snapshot.velib_count} bornes géolocalisées</Text>
        <Text style={styles.detail}>{snapshot.matched_count} bornes avec météo voisine · {snapshot.unmatched_count} sans météo · rayon {snapshot.rayon_km} km</Text>
        <Text style={snapshot.state === 'meteo_indisponible' || snapshot.located_count === 0 ? styles.warning : styles.detail}>{snapshot.message}</Text>
      </>}
      <Pressable accessibilityRole="button" disabled={busy} onPress={() => void run()} style={[styles.button, busy && styles.disabled]}>
        <Text style={styles.buttonText}>{busy ? 'Opération en cours…' : resumable ? 'Reprendre le suivi' : 'Nouveau snapshot'}</Text>
      </Pressable>
      {snapshot?.state === 'meteo_indisponible' && !resumable && <Pressable disabled={busy} onPress={() => void run(snapshot)} style={styles.secondary}><Text style={styles.link}>Réessayer la météo du même relevé</Text></Pressable>}
      <Pressable disabled={busy} onPress={() => void refresh()}><Text style={styles.link}>Vérifier la connexion / charger le dernier résultat</Text></Pressable>
      <Text style={styles.server}>{online ? 'Backend joignable' : 'Connexion à vérifier'} · {API_URL || 'Adresse API non configurée'}</Text>
      <Text style={styles.detail}>Rouge : Station vide dans ce snapshot. Le passage à zéro se vérifie séparément avec la commande alert.</Text>
    </ScrollView>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  page:{flex:1,backgroundColor:'#f6f8f6'},header:{padding:18,paddingBottom:12},eyebrow:{fontSize:10,letterSpacing:1.5,color:'#45636a',fontWeight:'700'},title:{fontSize:30,fontWeight:'800',color:'#123b42',marginVertical:4},date:{color:'#45636a',fontSize:12},
  toolbar:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',paddingHorizontal:16,paddingBottom:8},toggle:{flexDirection:'row',alignItems:'center',gap:4},small:{padding:8},panel:{flexGrow:0,maxHeight:'43%',backgroundColor:'#fff'},progress:{flexDirection:'row',alignItems:'center',gap:10},summary:{fontWeight:'700',color:'#123b42'},detail:{color:'#526870',fontSize:12,lineHeight:18},warning:{color:'#80520b',backgroundColor:'#fff4dd',padding:10,fontSize:12,lineHeight:18},error:{color:'#a12b39',backgroundColor:'#fff0f1',padding:10,lineHeight:19},button:{backgroundColor:'#087c86',padding:15,borderRadius:12,alignItems:'center'},disabled:{opacity:0.5},buttonText:{color:'#fff',fontWeight:'700',fontSize:16},secondary:{borderColor:'#087c86',borderWidth:1,padding:12,borderRadius:10,alignItems:'center'},link:{color:'#087c86',fontWeight:'600',fontSize:12},server:{fontSize:10,color:'#64777e'},
});
