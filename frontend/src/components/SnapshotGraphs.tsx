import { useMemo } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { SnapshotStats } from '../api/client';
import { PlotPoint, temperatureDomain, upperBound } from '../utils/scatter';
import { ScatterPlot } from './ScatterPlot';

const format = (n: number) => n.toLocaleString('fr-FR', { maximumFractionDigits: 1 });
export function SnapshotGraphs({ stats }: { stats: SnapshotStats }) {
  const capacityPoints = useMemo<PlotPoint[]>(() => (stats.capacity_points ?? []).map(p => ({
    id: p.stationcode, name: p.name, x: p.capacity, y: p.numbikesavailable, empty: p.numbikesavailable === 0,
    detail: `${format(p.numbikesavailable)} vélos sur ${format(p.capacity)} places`,
  })), [stats.capacity_points]);
  const temperaturePoints = useMemo<PlotPoint[]>(() => (stats.temperature_points ?? []).map(p => ({
    id: p.stationcode, name: p.name, x: p.temperature_c, y: p.fill_rate_pct, empty: p.numbikesavailable === 0,
    detail: `${format(p.numbikesavailable)} vélos sur ${format(p.capacity)} places · ${format(p.fill_rate_pct)} %\n${format(p.temperature_c)} °C · Poste ${p.meteo_station_nom} (${p.meteo_station_id})`,
  })), [stats.temperature_points]);
  return <View style={styles.section} testID="snapshot-graphs">
    <Text style={styles.heading}>Graphiques</Text>
    <View style={styles.card}>
      <Text style={styles.title}>Capacité et vélos disponibles</Text>
      <Text style={styles.caption}>{capacityPoints.length} stations représentées sur {stats.station_count}. Capacité et disponibilité connues requises.</Text>
      {capacityPoints.length ? <ScatterPlot points={capacityPoints} xDomain={[0, upperBound(Math.max(...capacityPoints.map(p => p.x)))]} yDomain={[0, upperBound(Math.max(...capacityPoints.map(p => p.y)))]}
        xLabel="Capacité totale (places)" yLabel="Vélos disponibles (vélos)" testID="capacity-scatter" />
        : <Text style={styles.empty}>Données insuffisantes : capacité ou disponibilité inconnue. Un nouveau snapshot récupère les valeurs disponibles dans la source Vélib’.</Text>}
    </View>
    <View style={styles.card}>
      <Text style={styles.title}>Température et disponibilité</Text>
      {temperaturePoints.length ? <>
        <Text style={styles.caption}>{temperaturePoints.length} stations représentées · {stats.temperature_weather_station_count} postes météo distincts. Plusieurs stations peuvent partager la même observation.</Text>
        <ScatterPlot points={temperaturePoints} xDomain={temperatureDomain(temperaturePoints.map(p => p.x))} yDomain={[0, upperBound(Math.max(100, ...temperaturePoints.map(p => p.y)))]}
          xLabel="Température observée (°C)" yLabel="Taux de remplissage (%)" testID="temperature-scatter" />
        <Text style={styles.caption}>Remplissage = vélos disponibles / capacité × 100. Capacité positive, disponibilité connue et observation réelle associée requises.</Text>
      </> : <Text style={styles.empty} testID="weather-scatter-unavailable">Graphique météo indisponible</Text>}
      <Text style={styles.caption}>Comparaison des observations du relevé. Ces points ne permettent pas de conclure que la température cause la disponibilité.</Text>
    </View>
  </View>;
}
const styles = StyleSheet.create({
  section: { gap: 16 }, heading: { color: '#123b42', fontWeight: '800', fontSize: 22 }, card: { backgroundColor: '#fff', borderRadius: 18, padding: 16, gap: 12 },
  title: { color: '#123b42', fontWeight: '800', fontSize: 18 }, caption: { fontSize: 11, lineHeight: 17, color: '#526b70' },
  empty: { paddingVertical: 16, color: '#80520b', fontSize: 13, lineHeight: 19 },
});
