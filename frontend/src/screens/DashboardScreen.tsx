import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSnapshot } from '../state/SnapshotContext';
import { SwipeArea } from '../components/SwipeArea';
import { SnapshotGraphs } from '../components/SnapshotGraphs';

const number = (value: number | null, digits = 0) => value === null ? 'Inconnu' : value.toLocaleString('fr-FR', { maximumFractionDigits: digits });
function Kpi({ label, value, detail, accent = false }: { label: string; value: string; detail: string; accent?: boolean }) {
  return <View style={[styles.kpi, accent && styles.kpiAccent]}><Text style={styles.kpiLabel}>{label}</Text><Text style={[styles.kpiValue, accent && styles.emptyValue]}>{value}</Text><Text style={styles.caption}>{detail}</Text></View>;
}
function Bar({ label, value, max, unit, count, color }: { label: string; value: number | null; max: number; unit: string; count: number; color: string }) {
  return <View style={styles.barGroup} accessible accessibilityLabel={`${label} : ${value === null ? 'Données insuffisantes' : `${number(value, 1)} ${unit}`} ; ${count} stations`}>
    <View style={styles.barHeading}><Text style={styles.barLabel}>{label}</Text><Text style={styles.barValue}>{value === null ? '—' : `${number(value, 1)} ${unit}`}</Text></View>
    {value === null ? <Text style={styles.insufficient}>Données insuffisantes · {count} station</Text> : <>
      <View style={styles.track}><View style={[styles.fill, { backgroundColor: color, width: `${Math.min(100, value / max * 100)}%` }]} /></View>
      <Text style={styles.caption}>{number(count)} station{count > 1 ? 's' : ''}</Text>
    </>}
  </View>;
}
export function DashboardScreen() {
  const { snapshot, stats, statsError, refreshing, refresh } = useSnapshot();
  return <SwipeArea style={styles.page} testID="dashboard-content"><ScrollView contentContainerStyle={styles.content}>
    <View><Text style={styles.eyebrow}>TABLEAU DE BORD</Text><Text style={styles.title}>Le relevé en chiffres</Text></View>
    {!snapshot ? <View style={styles.card}>{refreshing ? <ActivityIndicator color="#087c86" /> : <Text style={styles.body}>Aucun relevé chargé. Lancez « Nouveau snapshot » pour afficher les indicateurs.</Text>}</View>
      : !stats ? <View style={styles.card}><Text style={styles.body}>Statistiques indisponibles pour ce relevé.</Text><Pressable accessibilityRole="button" disabled={refreshing} onPress={() => void refresh()} style={styles.retry}><Text style={styles.link}>Recharger les statistiques</Text></Pressable>{!!statsError && <Text style={styles.caption}>Le détail est accessible dans « Détails ».</Text>}</View> : <>
        <View style={styles.grid}>
          <Kpi label="Disponibilité connue" value={number(stats.known_availability_count)} detail={`${number(stats.unknown_availability_count)} inconnue(s) · ${number(stats.station_count)} stations au total`} />
          <Kpi label="Vélos disponibles" value={number(stats.available_bikes)} detail="Vélos · stations connues" />
          <Kpi label="Stations vides" value={number(stats.empty_count)} detail={stats.empty_share_pct === null ? 'Part inconnue · aucune disponibilité connue' : `${number(stats.empty_share_pct, 1)} % des stations connues`} accent />
          <Kpi label="Couverture météo" value={`${number(stats.weather_matched_count)} / ${number(stats.station_count)}`} detail="Stations associées à une observation" />
        </View>
        {snapshot.weather_scope === 'postes_locaux' && <View style={styles.card}><Text style={styles.noticeTitle}>Météo locale disponible</Text><Text style={styles.body}>{snapshot.weather_count} postes parmi Montsouris, Le Bourget et Orly. Les stations situées à plus de {snapshot.rayon_km} km restent sans météo. Le paquet national n’est pas accessible avec la clé actuelle.</Text></View>}
        <SnapshotGraphs key={`${snapshot.id}:${snapshot.enriched_at}`} stats={stats} />
        {stats.weather_matched_count === 0 ? <View style={[styles.card, styles.weatherNotice]}><Text style={styles.noticeTitle}>Météo indisponible</Text><Text style={styles.body}>Les KPI Vélib’ restent disponibles. Les comparaisons apparaîtront après l’association d’observations météo.</Text></View> : <>
          <View style={styles.card} testID="rain-chart">
            <Text style={styles.chartTag}>PRÉCIPITATIONS · mm / heure</Text><Text style={styles.chartTitle}>Pluie et stations vides</Text>
            <Text style={styles.body}>Part de stations à zéro vélo dans chaque groupe.</Text>
            {stats.rain_groups.map((group, i) => <Bar key={group.label} label={group.label} value={group.empty_share_pct} max={100} unit="%" count={group.station_count} color={i === 0 ? '#087c86' : '#557e87'} />)}
            <Text style={styles.caption}>Pluie mesurée : &gt; 0 mm · pas de pluie mesurée : 0 mm. Mesures absentes ou invalides exclues. Échelle : 0 à 100 %.</Text>
          </View>
          <View style={styles.card} testID="temperature-chart">
            <Text style={styles.chartTag}>TEMPÉRATURE · °C</Text><Text style={styles.chartTitle}>Disponibilité moyenne par température</Text>
            <Text style={styles.body}>Nombre moyen de vélos disponibles par station.</Text>
            {stats.temperature_bins.map(bin => <Bar key={bin.label} label={bin.label} value={bin.mean_bikes} max={Math.max(1, ...stats.temperature_bins.map(b => b.mean_bikes ?? 0))} unit="vélos/station" count={bin.station_count} color="#087c86" />)}
            <Text style={styles.caption}>Disponibilité connue et température valide requises. Bornes inférieures incluses, bornes supérieures exclues.</Text>
          </View>
        </>}
        <Text style={styles.method}>Comparaison descriptive du snapshot. Ces résultats ne suffisent pas à établir que la météo cause une variation. L’observation provient du poste météo voisin.</Text>
      </>}
  </ScrollView></SwipeArea>;
}
const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: '#eef3f1' }, content: { padding: 16, gap: 16, paddingBottom: 24 },
  eyebrow: { color: '#08707a', fontSize: 10, fontWeight: '800', letterSpacing: 1.5 }, title: { color: '#123b42', fontSize: 23, fontWeight: '800', marginTop: 4 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  kpi: { flexGrow: 1, flexBasis: '46%', padding: 14, gap: 8, borderRadius: 16, backgroundColor: '#fff', borderWidth: 1, borderColor: '#e0e9e5' },
  kpiAccent: { backgroundColor: '#fff3ee', borderColor: '#f1ded6' }, kpiLabel: { fontSize: 12, fontWeight: '600', color: '#45636a' },
  kpiValue: { fontSize: 26, fontWeight: '800', color: '#123b42' }, emptyValue: { color: '#a33c36' },
  caption: { fontSize: 11, lineHeight: 16, color: '#526b70' }, card: { padding: 16, borderRadius: 18, backgroundColor: '#fff', gap: 10 },
  chartTag: { fontSize: 9, fontWeight: '800', letterSpacing: 1, color: '#08707a' }, chartTitle: { color: '#123b42', fontSize: 18, fontWeight: '800' },
  body: { color: '#45636a', fontSize: 13, lineHeight: 19 }, barGroup: { marginVertical: 7, gap: 7 },
  barHeading: { flexDirection: 'row', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }, barLabel: { fontSize: 12, fontWeight: '600', color: '#123b42' },
  barValue: { fontSize: 12, fontWeight: '700', color: '#08707a' }, track: { height: 10, backgroundColor: '#edf2f0', borderRadius: 5, overflow: 'hidden' }, fill: { height: 10, borderRadius: 5 },
  insufficient: { color: '#64777e', fontSize: 12, fontStyle: 'italic' }, weatherNotice: { backgroundColor: '#fff5e3' }, noticeTitle: { color: '#80520b', fontWeight: '700', fontSize: 16 },
  method: { color: '#526b70', fontSize: 11, lineHeight: 17 }, retry: { minHeight: 44, justifyContent: 'center' }, link: { color: '#08707a', fontWeight: '700', fontSize: 13 },
});
