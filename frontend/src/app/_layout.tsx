import { Tabs, router } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { ScreenHeader } from '../components/ScreenHeader';
import { SnapshotActions } from '../components/SnapshotActions';
import { SnapshotProvider } from '../state/SnapshotContext';

export default function RootLayout() {
  return <SafeAreaProvider><SnapshotProvider><StatusBar style="dark" /><SafeAreaView style={styles.page} edges={['top', 'left', 'right', 'bottom']}>
    <ScreenHeader />
    <Tabs detachInactiveScreens={false} screenOptions={{ headerShown: false, lazy: false, freezeOnBlur: false }} tabBar={({ state }) => <View>
      <SnapshotActions />
      <View style={styles.tabs} accessibilityRole="tablist">
        {state.routes.map((route, index) => {
          const selected = index === state.index;
          return <Pressable key={route.key} accessibilityRole="tab" accessibilityState={{ selected }} onPress={() => router.navigate(route.name === 'index' ? '/' : '/dashboard')} style={[styles.tab, selected && styles.selected]}>
            <Text style={[styles.tabIcon, selected && styles.active]}>{route.name === 'index' ? '◎' : '▥'}</Text>
            <Text style={[styles.tabLabel, selected && styles.active]}>{route.name === 'index' ? 'Carte' : 'Tableau de bord'}</Text>
          </Pressable>;
        })}
      </View>
    </View>}>
      <Tabs.Screen name="index" options={{ title: 'Carte' }} />
      <Tabs.Screen name="dashboard" options={{ title: 'Tableau de bord' }} />
    </Tabs>
  </SafeAreaView></SnapshotProvider></SafeAreaProvider>;
}
const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: '#f6f8f6' }, tabs: { flexDirection: 'row', borderTopWidth: 1, borderTopColor: '#e1e9e7', backgroundColor: '#fff' },
  tab: { flex: 1, minHeight: 54, alignItems: 'center', justifyContent: 'center', gap: 1, borderTopWidth: 3, borderTopColor: 'transparent' },
  selected: { backgroundColor: '#edf7f5', borderTopColor: '#087c86' }, tabLabel: { fontSize: 12, fontWeight: '600', color: '#526b70' }, tabIcon: { fontSize: 18, color: '#526b70' }, active: { color: '#08707a', fontWeight: '800' },
});
