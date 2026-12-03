import { StyleSheet, Text } from 'react-native';
import { usePathname } from 'expo-router';
import { useSnapshot } from '../state/SnapshotContext';
import { SwipeArea } from './SwipeArea';

export function ScreenHeader() {
  const { snapshot } = useSnapshot();
  const dashboard = usePathname() === '/dashboard';
  return <SwipeArea style={styles.header} testID="page-header">
    <Text style={styles.eyebrow}>GRAND PARIS · OBSERVATIONS</Text>
    <Text style={styles.title}>L’Alerte Vélib’</Text>
    <Text testID="snapshot-time" style={styles.date}>{snapshot ? `Relevé du ${new Date(snapshot.collected_at).toLocaleString('fr-FR')}` : 'Aucun relevé chargé'}</Text>
    <Text style={styles.hint}>{dashboard ? 'Glissez ici vers la droite pour la carte ←' : 'Glissez ici vers la gauche pour les chiffres →'}</Text>
  </SwipeArea>;
}
const styles = StyleSheet.create({
  header: { paddingHorizontal: 18, paddingTop: 10, paddingBottom: 8, backgroundColor: '#f6f8f6' },
  eyebrow: { fontSize: 9, letterSpacing: 1.6, fontWeight: '700', color: '#526b70' },
  title: { fontSize: 26, fontWeight: '800', color: '#123b42', marginVertical: 3 },
  date: { fontSize: 12, color: '#45636a' }, hint: { fontSize: 10, color: '#526b70', marginTop: 6 },
});
