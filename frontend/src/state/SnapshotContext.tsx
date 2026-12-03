import { createContext, PropsWithChildren, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { ApiError, Job, Snapshot, SnapshotStats, getJob, getSnapshot, getStats, health, latest, startSnapshot } from '../api/client';

function useSnapshotState() {
  const [data, setData] = useState<{ snapshot: Snapshot | null; stats: SnapshotStats | null }>({ snapshot: null, stats: null });
  const [job, setJob] = useState<Job | null>(null);
  const [busy, setBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(true);
  const [error, setError] = useState('');
  const [statsError, setStatsError] = useState('');
  const [online, setOnline] = useState<boolean | null>(null);
  const [mapRefresh, setMapRefresh] = useState(0);
  const [resumable, setResumable] = useState(false);
  const locked = useRef(false);
  const alive = useRef(true);
  const generation = useRef(0);
  const refreshingRef = useRef(false);
  const pending = useRef<string | null>(null);
  const requestKey = useRef<string | null>(null);
  const retryTarget = useRef<Snapshot | undefined>(undefined);

  const commit = useCallback(async (snapshot: Snapshot) => {
    const version = ++generation.current;
    let stats: SnapshotStats | null = null;
    let failure = '';
    try { stats = await getStats(snapshot.id); }
    catch (e) { failure = (e as Error).message; }
    if (!alive.current || version !== generation.current) return;
    setData({ snapshot, stats }); setStatsError(failure);
    setMapRefresh(value => value + 1);
  }, []);

  const refresh = useCallback(async () => {
    if (locked.current || refreshingRef.current) return;
    refreshingRef.current = true; setRefreshing(true); setError('');
    try {
      await health();
      if (!alive.current) return;
      setOnline(true);
      try { await commit(await latest()); }
      catch (e) { if (!(e instanceof ApiError && e.status === 404)) throw e; }
    } catch (e) {
      if (alive.current) { setOnline(false); setError((e as Error).message); }
    } finally {
      refreshingRef.current = false;
      if (alive.current) setRefreshing(false);
    }
  }, [commit]);

  const follow = useCallback(async (id: string) => {
    pending.current = id;
    while (alive.current) {
      const next = await getJob(id);
      if (!alive.current) return;
      setJob(next);
      if (['termine', 'meteo_indisponible', 'erreur'].includes(next.state)) {
        // Garder le suivi reprenable si la lecture du résultat échoue après le travail.
        if (next.state !== 'erreur' && next.snapshot_id) await commit(await getSnapshot(next.snapshot_id));
        pending.current = null; requestKey.current = null;
        if (next.state === 'erreur') throw new Error(next.message);
        return;
      }
      await new Promise(resolve => setTimeout(resolve, 1500));
    }
  }, [commit]);

  const run = useCallback(async (retry?: Snapshot) => {
    if (locked.current || refreshingRef.current) return;
    locked.current = true; setBusy(true); setError('');
    if (!pending.current) setJob(null);
    try {
      await health(); setOnline(true);
      if (!pending.current) {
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
      if (alive.current) { setBusy(false); setResumable(Boolean(pending.current || requestKey.current)); }
    }
  }, [follow]);

  useEffect(() => {
    alive.current = true;
    const timer = setTimeout(() => { void refresh(); }, 0);
    const listener = AppState.addEventListener('change', state => {
      if (state === 'active' && !locked.current) {
        if (pending.current || requestKey.current) void run(); else void refresh();
      }
    });
    return () => { alive.current = false; generation.current += 1; clearTimeout(timer); listener.remove(); };
  }, [refresh, run]);

  return { ...data, job, busy, refreshing, error, statsError, online, mapRefresh, resumable, refresh, run, setError };
}

const SnapshotContext = createContext<ReturnType<typeof useSnapshotState> | null>(null);
export function SnapshotProvider({ children }: PropsWithChildren) {
  const state = useSnapshotState();
  return <SnapshotContext.Provider value={state}>{children}</SnapshotContext.Provider>;
}
export function useSnapshot() {
  const state = useContext(SnapshotContext);
  if (!state) throw new Error('SnapshotProvider manquant');
  return state;
}
