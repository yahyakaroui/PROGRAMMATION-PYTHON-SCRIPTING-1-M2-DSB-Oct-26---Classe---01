import { useState } from 'react';
import { Pressable, StyleSheet, Switch, Text, View } from 'react-native';
import { ObservationMap } from '../components/ObservationMap';
import { SwipeArea } from '../components/SwipeArea';
import { useSnapshot } from '../state/SnapshotContext';

export function MainScreen() {
  const { snapshot, mapRefresh, setError } = useSnapshot();
  const [meteo, setMeteo] = useState(true);
  const [velib, setVelib] = useState(true);
  const [area, setArea] = useState<'france' | 'paris'>('paris');
  return <View style={styles.page}>
    <SwipeArea style={styles.toolbar}>
      <View style={styles.toggle}><Text style={styles.label}>Météo</Text><Switch accessibilityLabel="Couche Météo" value={meteo} onValueChange={setMeteo} trackColor={{ true: '#087c86' }} /></View>
      <View style={styles.toggle}><Text style={styles.label}>Vélib’</Text><Switch accessibilityLabel="Couche Vélib’" value={velib} onValueChange={setVelib} trackColor={{ true: '#087c86' }} /></View>
      <Pressable accessibilityRole="button" onPress={() => setArea(area === 'france' ? 'paris' : 'france')} style={styles.small}><Text style={styles.link}>{area === 'france' ? 'Grand Paris' : 'France'} ↗</Text></Pressable>
    </SwipeArea>
    <ObservationMap snapshot={snapshot} meteo={meteo} velib={velib} area={area} refreshToken={mapRefresh} onError={setError} />
    <SwipeArea style={styles.legend}><View style={styles.dot} /><Text style={styles.legendText}>Station vide = zéro vélo dans ce relevé</Text></SwipeArea>
  </View>;
}
const styles = StyleSheet.create({
  page: { flex: 1 }, toolbar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 12, backgroundColor: '#f6f8f6' },
  toggle: { flexDirection: 'row', alignItems: 'center', gap: 2 }, label: { fontSize: 12, color: '#123b42' },
  small: { paddingVertical: 12, paddingHorizontal: 4, minHeight: 44, justifyContent: 'center' }, link: { color: '#08707a', fontWeight: '700', fontSize: 12 },
  legend: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingVertical: 7, paddingHorizontal: 16, backgroundColor: '#fff' },
  dot: { width: 7, height: 7, borderRadius: 4, backgroundColor: '#be3744' }, legendText: { fontSize: 10, color: '#526b70', flexShrink: 1 },
});
