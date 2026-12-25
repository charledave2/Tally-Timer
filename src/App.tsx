import { useCallback, useEffect, useRef, useState } from 'react';
import { Eye, EyeOff, History, Moon, Sun, Undo2, X } from 'lucide-react';
import type {
  AppSettings,
  AppTab,
  ColorPaletteId,
  SavedRecord,
  TallySavePayload,
  TallyState,
  TimerConfig,
  TimerMode,
  TimerState,
  UndoPayload,
} from './types/app';
import { getPaletteById } from './constants/palettes';
import {
  loadRecords,
  loadSettings,
  loadTally,
  loadTimerState,
  saveRecords,
  saveSettings,
  saveTally,
  saveTimerState,
} from './utils/storage';
import { formatClock, getTimerElapsedMs } from './utils/time';
import { fireFeedback, primeAudioContext } from './utils/feedback';
import { useWakeLock } from './hooks/useWakeLock';
import { usePWAInstall } from './hooks/usePWAInstall';
import { TallyPage } from './components/TallyPage';
import { TimerPage } from './components/TimerPage';
import { HistorySheet } from './components/HistorySheet';
import { OnboardingTour } from './components/OnboardingTour';
import { PWAInstallButton } from './components/PWAInstallButton';
import { ThemePopover } from './components/ThemePopover';
import { SplashScreen } from './components/SplashScreen';

const ONBOARDING_KEY = 'tpt_onboarding_done_v1';

export default function App() {
  const [activeTab, setActiveTab] = useState<AppTab>('tally');
  const [settings, setSettings] = useState<AppSettings>(() => loadSettings());
  const [tally, setTally] = useState<TallyState>(() => loadTally());
  const [timer, setTimer] = useState<TimerState>(() => loadTimerState());
  const [records, setRecords] = useState<SavedRecord[]>(() => loadRecords());

  const [historyOpen, setHistoryOpen] = useState(false);
  const [themeMenuOpen, setThemeMenuOpen] = useState(false);
  const [showSplash, setShowSplash] = useState(true);
  const [floatingActive, setFloatingActive] = useState(false);
  const [installBannerDismissed, setInstallBannerDismissed] = useState(false);
  const { isInstallable, isInstalled } = usePWAInstall();
  const [tourStep, setTourStep] = useState<1 | 2 | null>(() => {
    try {
      return localStorage.getItem(ONBOARDING_KEY) === '1' ? null : 1;
    } catch {
      return null;
    }
  });
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const [flashToken, setFlashToken] = useState(0);
  const [flashLabel, setFlashLabel] = useState<string | null>(null);
  const [undoToast, setUndoToast] = useState<UndoPayload | null>(null);

  const navSwitcherRef = useRef<HTMLElement | null>(null);
  const flashTimeoutRef = useRef<number | null>(null);
  const toastTimeoutRef = useRef<number | null>(null);
  const settingsRef = useRef(settings);
  const tallyRef = useRef(tally);
  const timerRef = useRef(timer);
  const timerSessionIdRef = useRef<string>('');

  settingsRef.current = settings;
  tallyRef.current = tally;
  timerRef.current = timer;

  // Keep screen awake automatically while timer is running
  useWakeLock(timer.status === 'running');

  // Persist locally
  useEffect(() => saveSettings(settings), [settings]);
  useEffect(() => saveTally(tally), [tally]);
  useEffect(() => saveTimerState(timer), [timer]);
  useEffect(() => saveRecords(records), [records]);

  // Apply light/dark theme + color palette to <html> and Android system bars
  const isDark = settings.theme === 'dark';
  const activePalette = getPaletteById(settings.palette);

  useEffect(() => {
    const canvasColor = isDark ? activePalette.darkCanvas : activePalette.lightCanvas;
    document.documentElement.classList.toggle('dark', isDark);
    document.documentElement.setAttribute('data-palette', activePalette.id);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute('content', canvasColor);
    }
    const bridge = (
      window as unknown as {
        TPTNative?: { setTheme?: (dark: boolean, hexColor?: string) => void };
      }
    ).TPTNative;
    bridge?.setTheme?.(isDark, canvasColor);
  }, [isDark, activePalette]);

  // Flash cue helper
  const triggerVisualFlash = useCallback((label?: string) => {
    setFlashToken((t) => t + 1);
    if (label) {
      setFlashLabel(label);
      if (flashTimeoutRef.current) window.clearTimeout(flashTimeoutRef.current);
      flashTimeoutRef.current = window.setTimeout(() => {
        setFlashLabel(null);
      }, 1600);
    }
  }, []);

  // Toast helper
  const showToast = useCallback((message: string, onUndo?: () => void) => {
    const durationMs = onUndo ? 4500 : 3200;
    if (toastTimeoutRef.current) window.clearTimeout(toastTimeoutRef.current);
    setUndoToast({ id: Date.now(), message, durationMs, onUndo });
    toastTimeoutRef.current = window.setTimeout(() => {
      setUndoToast(null);
    }, durationMs);
  }, []);

  useEffect(() => {
    return () => {
      if (flashTimeoutRef.current) window.clearTimeout(flashTimeoutRef.current);
      if (toastTimeoutRef.current) window.clearTimeout(toastTimeoutRef.current);
    };
  }, []);

  // Background-safe timer evaluator (wall-clock delta)
  const evaluateTimer = useCallback(
    (currentNow: number) => {
      setNowMs(currentNow);

      setTimer((prev) => {
        if (prev.status !== 'running' || prev.anchorTimestamp === null) {
          return prev;
        }

        const elapsed = Math.max(0, prev.accumulatedMs + (currentNow - prev.anchorTimestamp));
        const { config } = prev;
        const activeSettings = settingsRef.current;

        if (config.mode === 'countdown') {
          if (elapsed >= config.targetDurationMs && !prev.overtimeAlerted) {
            const bridge = (
              window as unknown as {
                TPTNative?: { isOverlayActive?: () => boolean; startFloatingTimer?: unknown };
              }
            ).TPTNative;
            const hasNativeService = typeof bridge?.startFloatingTimer === 'function';
            // In native APK, FloatingTimerService is the single authoritative trigger for
            // the loud USAGE_ALARM sound, vibration, notification, and blinking overlay.
            if (hasNativeService) {
              return prev;
            }
            fireFeedback('complete', activeSettings);
            triggerVisualFlash('Overtime');
            return {
              ...prev,
              overtimeAlerted: true,
            };
          }

          if (config.intervalCueMs > 0) {
            const cueIndex = Math.floor(elapsed / config.intervalCueMs);
            if (cueIndex > prev.lastIntervalCueIndex) {
              fireFeedback('interval', activeSettings);
              triggerVisualFlash('Alert cue');
              return { ...prev, lastIntervalCueIndex: cueIndex };
            }
          }
          return prev;
        }

        // Stopwatch periodic cue
        if (config.intervalCueMs > 0) {
          const cueIndex = Math.floor(elapsed / config.intervalCueMs);
          if (cueIndex > prev.lastIntervalCueIndex) {
            fireFeedback('interval', activeSettings);
            triggerVisualFlash('Alert cue');
            return { ...prev, lastIntervalCueIndex: cueIndex };
          }
        }
        return prev;
      });
    },
    [triggerVisualFlash]
  );

  // Ticker + visibility catch-up (drives both Timer page and independent Tally elapsed clock)
  const tallyRunning = tally.startedAt !== null;
  useEffect(() => {
    if (timer.status !== 'running' && !tallyRunning) return;

    const msRate = timer.status === 'running' && settings.showMilliseconds ? 45 : 200;
    const id = window.setInterval(() => {
      evaluateTimer(Date.now());
    }, msRate);

    const onVisibility = () => {
      if (document.visibilityState === 'visible') {
        evaluateTimer(Date.now());
      }
    };

    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      window.clearInterval(id);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [timer.status, tallyRunning, settings.showMilliseconds, evaluateTimer]);

  const elapsedMs = getTimerElapsedMs(timer, nowMs);
  const tallyElapsedMs =
    tally.startedAt !== null ? Math.max(0, nowMs - tally.startedAt) : 0;
  const isCountdownOvertime =
    timer.config.mode === 'countdown' &&
    timer.status !== 'idle' &&
    elapsedMs >= timer.config.targetDurationMs;
  const countdownOvertimeMs = isCountdownOvertime
    ? Math.max(0, elapsedMs - timer.config.targetDurationMs)
    : 0;
  const timerClockMs =
    timer.config.mode === 'countdown'
      ? isCountdownOvertime
        ? countdownOvertimeMs
        : Math.max(0, timer.config.targetDurationMs - elapsedMs)
      : elapsedMs;

  // Dynamic document title when timer is running
  useEffect(() => {
    if (timer.status !== 'running') {
      document.title = 'Tally + Timer';
      return;
    }
    const prefix = isCountdownOvertime ? '+' : '';
    document.title = `${prefix}${formatClock(timerClockMs)} · Tally + Timer`;
  }, [timer.status, timerClockMs, isCountdownOvertime]);

  // Tally Handlers
  const handleIncrement = useCallback(() => {
    primeAudioContext();
    const now = Date.now();
    setNowMs(now);
    setTally((prev) => {
      const nextCount = prev.count + prev.step;
      const reachedGoal =
        prev.goal !== null && prev.goal > 0 && prev.count < prev.goal && nextCount >= prev.goal;
      fireFeedback(reachedGoal ? 'target' : 'tap', settingsRef.current);
      if (reachedGoal) {
        showToast(`Goal of ${prev.goal} reached`);
      }
      return {
        ...prev,
        count: nextCount,
        startedAt: prev.startedAt ?? now,
        lastUpdatedAt: now,
      };
    });
  }, [showToast]);

  const handleDecrement = useCallback(() => {
    primeAudioContext();
    setTally((prev) => {
      if (prev.count <= 0) return prev;
      fireFeedback('decrement', settingsRef.current);
      return {
        ...prev,
        count: Math.max(0, prev.count - prev.step),
        lastUpdatedAt: Date.now(),
      };
    });
  }, []);

  const handleResetTally = useCallback(() => {
    const prevCount = tallyRef.current.count;
    const prevStartedAt = tallyRef.current.startedAt;
    if (prevCount === 0 && prevStartedAt === null) return;
    setNowMs(Date.now());
    setTally((prev) => ({
      ...prev,
      count: 0,
      startedAt: null,
      lastUpdatedAt: Date.now(),
    }));
    showToast('Counter reset', () => {
      setTally((prev) => ({
        ...prev,
        count: prevCount,
        startedAt: prevStartedAt,
        lastUpdatedAt: Date.now(),
      }));
    });
  }, [showToast]);

  const handleSaveTally = useCallback(
    (payload: TallySavePayload) => {
      const current = tallyRef.current;
      if (current.count === 0) return;
      primeAudioContext();
      const now = Date.now();
      const durationMs =
        current.startedAt !== null ? Math.max(0, now - current.startedAt) : 0;
      const record: SavedRecord = {
        id: `rec-${now}-${Math.random().toString(36).slice(2, 6)}`,
        kind: 'tally',
        timestamp: now,
        count: current.count,
        goal: current.goal,
        durationMs,
        title: payload.title,
        category: payload.category,
        note: payload.note || undefined,
      };
      setRecords((prev) => [record, ...prev].slice(0, 150));
      setNowMs(now);
      setTally((prev) => ({
        ...prev,
        count: 0,
        startedAt: null,
        lastUpdatedAt: now,
      }));
      fireFeedback('tap', settingsRef.current);
      showToast(`Saved "${payload.title}"`);
    },
    [showToast]
  );

  const handleStepChange = useCallback((step: number) => {
    setTally((prev) => ({ ...prev, step }));
  }, []);

  const handleGoalChange = useCallback((goal: number | null) => {
    setTally((prev) => ({ ...prev, goal }));
  }, []);

  // Shared deduped Timer History writer (prevents duplicate entries across 00:00, Reset/Stop, and native queue)
  const commitTimerRecord = useCallback((record: SavedRecord) => {
    if (!record.durationMs || record.durationMs <= 0) return;
    setRecords((prev) => {
      const idx = prev.findIndex((r) => r.id === record.id);
      if (idx !== -1) {
        const next = [...prev];
        next[idx] = { ...prev[idx], ...record };
        return next;
      }
      return [record, ...prev].slice(0, 150);
    });
  }, []);

  const formatTimerSavedToast = useCallback((record: SavedRecord, wasStopped = false) => {
    const label = record.kind === 'countdown' ? 'timer' : 'stopwatch';
    if (record.kind === 'countdown' && record.overtimeMs && record.overtimeMs > 0) {
      return `Stopped & saved (+${formatClock(record.overtimeMs)} OT)`;
    }
    return `${wasStopped ? 'Stopped & saved' : 'Saved'} ${label}: ${formatClock(record.durationMs ?? 0)}`;
  }, []);

  // Timer Handlers
  const handleStartPause = useCallback(() => {
    primeAudioContext();
    const now = Date.now();
    setNowMs(now);

    setTimer((prev) => {
      if (prev.status === 'running' && prev.anchorTimestamp !== null) {
        const banked = prev.accumulatedMs + (now - prev.anchorTimestamp);
        const bridge = (
          window as unknown as { TPTNative?: { dismissTimerAlarm?: () => void } }
        ).TPTNative;
        bridge?.dismissTimerAlarm?.();
        fireFeedback('tap', settingsRef.current);
        return {
          ...prev,
          status: 'paused',
          anchorTimestamp: null,
          accumulatedMs: banked,
        };
      }

      if (prev.status === 'completed') {
        timerSessionIdRef.current = `tsess-${now}`;
        fireFeedback('tap', settingsRef.current);
        return {
          ...prev,
          status: 'running',
          anchorTimestamp: now,
          accumulatedMs: 0,
          lastIntervalCueIndex: 0,
          overtimeAlerted: false,
          laps: [],
        };
      }

      if (!timerSessionIdRef.current || (prev.accumulatedMs === 0 && prev.status === 'idle')) {
        timerSessionIdRef.current = `tsess-${now}`;
      }
      fireFeedback('tap', settingsRef.current);
      return {
        ...prev,
        status: 'running',
        anchorTimestamp: now,
      };
    });
  }, []);

  const dismissNativeAlarm = useCallback(() => {
    const bridge = (
      window as unknown as { TPTNative?: { dismissTimerAlarm?: () => void } }
    ).TPTNative;
    bridge?.dismissTimerAlarm?.();
  }, []);

  const handleRestartTimer = useCallback(() => {
    dismissNativeAlarm();
    primeAudioContext();
    const now = Date.now();
    timerSessionIdRef.current = `tsess-${now}`;
    setNowMs(now);
    fireFeedback('tap', settingsRef.current);
    setTimer((prev) => ({
      ...prev,
      status: 'running',
      anchorTimestamp: now,
      accumulatedMs: 0,
      lastIntervalCueIndex: 0,
      overtimeAlerted: false,
      laps: [],
    }));
  }, [dismissNativeAlarm]);

  const handleResetTimer = useCallback(() => {
    dismissNativeAlarm();
    const now = Date.now();
    const prev = timerRef.current;
    const currentElapsed = getTimerElapsedMs(prev, now);
    if (currentElapsed === 0 && prev.status === 'idle') return;

    const isCountdown = prev.config.mode === 'countdown';
    const isOvertime = isCountdown && currentElapsed >= prev.config.targetDurationMs;
    const sessionId = timerSessionIdRef.current || `tsess-${now}`;

    // Auto-save to Timer History whenever elapsed > 0 (normal countdown, overtime, or stopwatch)
    if (currentElapsed > 0) {
      const overtimeMs =
        isCountdown && currentElapsed > prev.config.targetDurationMs
          ? currentElapsed - prev.config.targetDurationMs
          : 0;
      const record: SavedRecord = {
        id: sessionId,
        kind: prev.config.mode,
        timestamp: now,
        durationMs: currentElapsed,
        targetDurationMs: isCountdown ? prev.config.targetDurationMs : undefined,
        overtimeMs: isCountdown ? overtimeMs : undefined,
        lapCount: prev.config.mode === 'stopwatch' ? prev.laps.length : 0,
      };
      commitTimerRecord(record);
      showToast(formatTimerSavedToast(record, isOvertime));
    }

    timerSessionIdRef.current = '';
    setNowMs(now);
    fireFeedback('decrement', settingsRef.current);
    setTimer((curr) => ({
      ...curr,
      status: 'idle',
      anchorTimestamp: null,
      accumulatedMs: 0,
      lastIntervalCueIndex: 0,
      overtimeAlerted: false,
      laps: [],
    }));
  }, [dismissNativeAlarm, commitTimerRecord, showToast, formatTimerSavedToast]);

  const handleSaveTimer = useCallback(() => {
    dismissNativeAlarm();
    const now = Date.now();
    const currentElapsed = getTimerElapsedMs(timer, now);
    if (currentElapsed === 0 && timer.status === 'idle') return;
    primeAudioContext();
    const isCountdown = timer.config.mode === 'countdown';
    const overtimeMs =
      isCountdown && currentElapsed > timer.config.targetDurationMs
        ? currentElapsed - timer.config.targetDurationMs
        : 0;
    const record: SavedRecord = {
      id: `rec-${now}-${Math.random().toString(36).slice(2, 6)}`,
      kind: timer.config.mode,
      timestamp: now,
      durationMs: currentElapsed,
      targetDurationMs: isCountdown ? timer.config.targetDurationMs : undefined,
      overtimeMs: isCountdown ? overtimeMs : undefined,
      lapCount: timer.config.mode === 'stopwatch' ? timer.laps.length : 0,
    };
    setRecords((prev) => [record, ...prev].slice(0, 100));
    fireFeedback('tap', settingsRef.current);

    if (isCountdown) {
      setNowMs(now);
      setTimer((prev) => ({
        ...prev,
        status: 'idle',
        anchorTimestamp: null,
        accumulatedMs: 0,
        lastIntervalCueIndex: 0,
        overtimeAlerted: false,
        laps: [],
      }));
    }

    if (isCountdown && overtimeMs > 0) {
      showToast(`Saved countdown (+${formatClock(overtimeMs)} OT)`);
    } else {
      showToast(`Saved ${timer.config.mode}: ${formatClock(currentElapsed)}`);
    }
  }, [timer, showToast, dismissNativeAlarm]);

  const handleLap = useCallback(() => {
    primeAudioContext();
    const now = Date.now();

    setTimer((prev) => {
      if (prev.config.mode !== 'stopwatch') return prev;
      const splitMs =
        prev.status === 'running' && prev.anchorTimestamp !== null
          ? prev.accumulatedMs + (now - prev.anchorTimestamp)
          : prev.accumulatedMs;
      if (splitMs === 0 && prev.status === 'idle') return prev;
      const lastSplit = prev.laps.length > 0 ? prev.laps[0].splitMs : 0;
      const nextIndex = prev.laps.length + 1;
      const entry = {
        id: `lap-${now}-${nextIndex}`,
        index: nextIndex,
        splitMs,
        deltaMs: Math.max(0, splitMs - lastSplit),
        timestamp: now,
      };
      fireFeedback('tap', settingsRef.current);
      return { ...prev, laps: [entry, ...prev.laps] };
    });
  }, []);

  const handleModeChange = useCallback((mode: TimerMode) => {
    setNowMs(Date.now());
    setTimer((prev) => {
      if (prev.config.mode === mode) return prev;
      return {
        ...prev,
        config: { ...prev.config, mode },
        status: 'idle',
        anchorTimestamp: null,
        accumulatedMs: 0,
        lastIntervalCueIndex: 0,
        overtimeAlerted: false,
        laps: [],
      };
    });
  }, []);

  const handleUpdateTimerConfig = useCallback((patch: Partial<TimerConfig>) => {
    setNowMs(Date.now());
    setTimer((prev) => {
      const shouldReset =
        prev.status === 'completed' ||
        prev.status === 'running' ||
        (patch.targetDurationMs !== undefined && prev.overtimeAlerted);
      return {
        ...prev,
        config: { ...prev.config, ...patch },
        status: shouldReset ? 'idle' : prev.status,
        anchorTimestamp: shouldReset ? null : prev.anchorTimestamp,
        accumulatedMs: shouldReset ? 0 : prev.accumulatedMs,
        lastIntervalCueIndex: 0,
        overtimeAlerted: false,
      };
    });
  }, []);

  const handleClearLaps = useCallback(() => {
    setTimer((prev) => ({ ...prev, laps: [] }));
  }, []);

  // History Handlers
  const handleDeleteRecord = useCallback((id: string) => {
    setRecords((prev) => prev.filter((r) => r.id !== id));
  }, []);

  const handleClearScopeRecords = useCallback(() => {
    const isTally = activeTab === 'tally';
    const matching = records.filter((r) =>
      isTally ? r.kind === 'tally' : r.kind === 'countdown' || r.kind === 'stopwatch'
    );
    if (matching.length === 0) return;
    const backup = records;
    setRecords((prev) =>
      prev.filter((r) =>
        isTally ? r.kind !== 'tally' : r.kind === 'tally'
      )
    );
    showToast(isTally ? 'Tally history cleared' : 'Timer history cleared', () =>
      setRecords(backup)
    );
  }, [activeTab, records, showToast]);

  // Desktop keyboard shortcuts + volume button / native APK bridge for Tally
  useEffect(() => {
    const isBlockedByOverlayOrInput = (target: EventTarget | null) => {
      if (historyOpen) return true;
      if (document.querySelector('[role="dialog"]')) return true;
      const el = target as HTMLElement | null;
      if (
        el &&
        (el.tagName === 'INPUT' ||
          el.tagName === 'TEXTAREA' ||
          el.tagName === 'SELECT' ||
          el.isContentEditable)
      ) {
        return true;
      }
      return false;
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (historyOpen) {
        if (e.key === 'Escape') setHistoryOpen(false);
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (isBlockedByOverlayOrInput(e.target)) return;

      if (activeTab === 'tally') {
        if (
          e.code === 'Space' ||
          e.key === '+' ||
          e.key === '=' ||
          e.key === 'ArrowUp' ||
          e.key === 'AudioVolumeUp' ||
          e.key === 'VolumeUp'
        ) {
          e.preventDefault();
          handleIncrement();
        } else if (
          e.key === '-' ||
          e.key === 'ArrowDown' ||
          e.key === 'AudioVolumeDown' ||
          e.key === 'VolumeDown'
        ) {
          e.preventDefault();
          handleDecrement();
        } else if (e.key === 'r' || e.key === 'R') {
          handleResetTally();
        }
      } else {
        if (e.code === 'Space') {
          e.preventDefault();
          handleStartPause();
        } else if ((e.key === 'l' || e.key === 'L') && timer.config.mode === 'stopwatch') {
          e.preventDefault();
          handleLap();
        } else if ((e.key === 'r' || e.key === 'R') && timer.status !== 'running') {
          e.preventDefault();
          handleResetTimer();
        }
      }
    };

    // Native Android APK (Capacitor/TWA) bridge: dispatchEvent(new CustomEvent('tpt:volume-tally', { detail: { direction: 'up' | 'down' } }))
    const onVolumeBridge = (e: Event) => {
      if (activeTab !== 'tally') return;
      if (isBlockedByOverlayOrInput(document.activeElement)) return;
      const detail = (e as CustomEvent<{ direction?: 'up' | 'down' }>).detail;
      if (detail?.direction === 'up') {
        handleIncrement();
      } else if (detail?.direction === 'down') {
        handleDecrement();
      }
    };

    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('tpt:volume-tally', onVolumeBridge);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('tpt:volume-tally', onVolumeBridge);
    };
  }, [
    activeTab,
    historyOpen,
    timer.config.mode,
    timer.status,
    handleIncrement,
    handleDecrement,
    handleResetTally,
    handleStartPause,
    handleLap,
    handleResetTimer,
  ]);

  // Tell native Android APK shell whether Volume Up/Down should control the Tally counter
  useEffect(() => {
    const bridge = (
      window as unknown as {
        TPTNative?: { setVolumeMode?: (enabled: boolean) => void };
      }
    ).TPTNative;
    bridge?.setVolumeMode?.(activeTab === 'tally' && !historyOpen);
  }, [activeTab, historyOpen]);

  const nativeHydratedRef = useRef(false);
  const lastNativeStateRef = useRef<string | null>(null);
  const lastNativeCueRef = useRef<string | null>(null);

  // Helper to serialize timer state for native FloatingTimerService
  const buildFloatingPayload = useCallback(
    (syncKind: 'state' | 'appearance' | 'cue' = 'state') => {
      const accentHex = isDark ? activePalette.darkAccent : activePalette.lightAccent;
      if (syncKind === 'appearance') {
        return JSON.stringify({ syncKind, accentHex, isDark });
      }
      if (syncKind === 'cue') {
        return JSON.stringify({
          syncKind,
          soundEnabled: settings.soundEnabled,
          hapticsEnabled: settings.hapticsEnabled,
        });
      }
      return JSON.stringify({
        syncKind: 'state',
        mode: timer.config.mode,
        running: timer.status === 'running',
        targetDurationMs: timer.config.targetDurationMs,
        accumulatedMs: timer.accumulatedMs,
        anchorTimestamp: timer.anchorTimestamp ?? 0,
        overtimeAlerted: Boolean(timer.overtimeAlerted),
        sessionId: timerSessionIdRef.current || '',
        accentHex,
        isDark,
        soundEnabled: settings.soundEnabled,
        hapticsEnabled: settings.hapticsEnabled,
      });
    },
    [
      timer,
      isDark,
      activePalette,
      settings.soundEnabled,
      settings.hapticsEnabled,
    ]
  );

  // Drain any auto-saved timer sessions persisted by FloatingTimerService while app was backgrounded/closed
  const flushNativePendingHistory = useCallback(() => {
    const bridge = (
      window as unknown as {
        TPTNative?: { drainPendingTimerHistory?: () => string };
      }
    ).TPTNative;
    if (typeof bridge?.drainPendingTimerHistory !== 'function') return;
    try {
      const raw = bridge.drainPendingTimerHistory();
      if (!raw) return;
      const items = JSON.parse(raw);
      if (!Array.isArray(items) || items.length === 0) return;
      for (const item of items) {
        if (!item || typeof item !== 'object') continue;
        const durationMs = typeof item.durationMs === 'number' ? item.durationMs : 0;
        if (durationMs <= 0) continue;
        const kind: TimerMode = item.kind === 'stopwatch' ? 'stopwatch' : 'countdown';
        const rec: SavedRecord = {
          id: typeof item.id === 'string' && item.id ? item.id : `tsess-${Date.now()}`,
          kind,
          timestamp: typeof item.timestamp === 'number' ? item.timestamp : Date.now(),
          durationMs,
          targetDurationMs:
            kind === 'countdown' && typeof item.targetDurationMs === 'number'
              ? item.targetDurationMs
              : undefined,
          overtimeMs:
            kind === 'countdown' && typeof item.overtimeMs === 'number'
              ? item.overtimeMs
              : undefined,
          lapCount:
            kind === 'stopwatch'
              ? Math.max(
                  typeof item.lapCount === 'number' ? item.lapCount : 0,
                  timerRef.current.config.mode === 'stopwatch' ? timerRef.current.laps.length : 0
                )
              : 0,
        };
        commitTimerRecord(rec);
      }
    } catch {
      // ignore malformed JSON
    }
  }, [commitTimerRecord]);

  // Apply authoritative state snapshot received from FloatingTimerService
  const applyNativeSnapshot = useCallback(
    (
      detail: {
        event?: string;
        mode?: TimerMode;
        running?: boolean;
        targetDurationMs?: number;
        accumulatedMs?: number;
        overlayVisible?: boolean;
        alarmTriggered?: boolean;
        soundEnabled?: boolean;
        hapticsEnabled?: boolean;
        sessionId?: string;
        savedSession?: {
          id?: string;
          kind?: TimerMode;
          timestamp?: number;
          durationMs?: number;
          targetDurationMs?: number;
          overtimeMs?: number;
          lapCount?: number;
        };
        updatedAt?: number;
      },
      isInitialHydration = false
    ) => {
      if (typeof detail.overlayVisible === 'boolean') {
        setFloatingActive(detail.overlayVisible);
      }
      if (detail.event === 'overlay_hidden') {
        setFloatingActive(false);
        return;
      }
      if (detail.event === 'alarm_triggered') {
        triggerVisualFlash('Overtime');
      }

      if (
        typeof detail.soundEnabled === 'boolean' ||
        typeof detail.hapticsEnabled === 'boolean'
      ) {
        const nextSound = detail.soundEnabled;
        const nextHaptics = detail.hapticsEnabled;
        setSettings((prev) => {
          const resolvedSound = typeof nextSound === 'boolean' ? nextSound : prev.soundEnabled;
          const resolvedHaptics =
            typeof nextHaptics === 'boolean' ? nextHaptics : prev.hapticsEnabled;
          lastNativeCueRef.current = `${resolvedSound}|${resolvedHaptics}`;
          if (resolvedSound === prev.soundEnabled && resolvedHaptics === prev.hapticsEnabled) {
            return prev;
          }
          return {
            ...prev,
            soundEnabled: resolvedSound,
            hapticsEnabled: resolvedHaptics,
          };
        });
      }

      if (detail.event === 'set_alert_cue') {
        return;
      }

      const now = Date.now();
      setNowMs(now);

      if (detail.event === 'reset') {
        // Flush any native pending queue first and enrich stopwatch session with React laps
        const saved = detail.savedSession;
        const currentLaps = timerRef.current.config.mode === 'stopwatch' ? timerRef.current.laps.length : 0;
        flushNativePendingHistory();
        if (saved && typeof saved.durationMs === 'number' && saved.durationMs > 0) {
          const kind: TimerMode = saved.kind === 'stopwatch' ? 'stopwatch' : 'countdown';
          const rec: SavedRecord = {
            id: typeof saved.id === 'string' && saved.id ? saved.id : `tsess-${now}`,
            kind,
            timestamp: typeof saved.timestamp === 'number' ? saved.timestamp : now,
            durationMs: saved.durationMs,
            targetDurationMs: kind === 'countdown' ? saved.targetDurationMs : undefined,
            overtimeMs: kind === 'countdown' ? saved.overtimeMs : undefined,
            lapCount: kind === 'stopwatch' ? currentLaps : 0,
          };
          commitTimerRecord(rec);
          showToast(formatTimerSavedToast(rec, Boolean(rec.overtimeMs && rec.overtimeMs > 0)));
        }
        timerSessionIdRef.current = '';
        setTimer((prev) => {
          lastNativeStateRef.current = `${prev.config.mode}|${prev.config.targetDurationMs}|idle|0|0|false`;
          return {
            ...prev,
            status: 'idle',
            accumulatedMs: 0,
            anchorTimestamp: null,
            lastIntervalCueIndex: 0,
            overtimeAlerted: false,
            laps: [],
          };
        });
        return;
      }

      if (typeof detail.sessionId === 'string' && detail.sessionId) {
        timerSessionIdRef.current = detail.sessionId;
      }

      if (detail.event === 'resume' || detail.event === 'open_app') {
        flushNativePendingHistory();
      }

      const deliveryLagMs =
        Boolean(detail.running) && typeof detail.updatedAt === 'number' && detail.updatedAt > 0
          ? Math.max(0, Math.min(5000, now - detail.updatedAt))
          : 0;

      setTimer((prev) => {
        const nextMode: TimerMode =
          detail.mode === 'stopwatch' ? 'stopwatch' : 'countdown';
        const nextRunning = Boolean(detail.running);
        const rawAccum =
          typeof detail.accumulatedMs === 'number'
            ? Math.max(0, detail.accumulatedMs)
            : prev.accumulatedMs;
        const nextAccum = nextRunning ? rawAccum + deliveryLagMs : rawAccum;
        const nextTarget =
          typeof detail.targetDurationMs === 'number'
            ? Math.max(1000, detail.targetDurationMs)
            : prev.config.targetDurationMs;
        const nextStatus = nextRunning
          ? 'running'
          : nextAccum > 0
          ? 'paused'
          : 'idle';
        const nextAnchor = nextRunning ? now : null;
        const authoritativeAlarm =
          isInitialHydration ||
          detail.event === 'add_minute' ||
          detail.event === 'dismiss' ||
          detail.event === 'resume' ||
          detail.event === 'open_app';
        const nextOvertimeAlerted = authoritativeAlarm
          ? Boolean(detail.alarmTriggered)
          : Boolean(detail.alarmTriggered || prev.overtimeAlerted);

        lastNativeStateRef.current = `${nextMode}|${nextTarget}|${nextStatus}|${nextAccum}|${nextAnchor ?? 0}|${nextOvertimeAlerted}`;

        return {
          ...prev,
          config: {
            ...prev.config,
            mode: nextMode,
            targetDurationMs: nextTarget,
          },
          status: nextStatus,
          accumulatedMs: nextAccum,
          anchorTimestamp: nextAnchor,
          overtimeAlerted: nextOvertimeAlerted,
        };
      });
    },
    [triggerVisualFlash, flushNativePendingHistory, commitTimerRecord, showToast, formatTimerSavedToast]
  );

  // Hydrate from authoritative FloatingTimerService on initial mount BEFORE any React sync runs
  useEffect(() => {
    flushNativePendingHistory();
    const bridge = (
      window as unknown as {
        TPTNative?: { getNativeTimerState?: () => string };
      }
    ).TPTNative;
    if (typeof bridge?.getNativeTimerState === 'function') {
      try {
        const raw = bridge.getNativeTimerState();
        if (raw) {
          const parsed = JSON.parse(raw);
          if (parsed && typeof parsed === 'object') {
            applyNativeSnapshot(parsed, true);
          }
        }
      } catch {
        // ignore malformed JSON
      }
    }
    nativeHydratedRef.current = true;
  }, [applyNativeSnapshot, flushNativePendingHistory]);

  // Sync only appearance changes (theme/palette) without ever touching running timer state
  useEffect(() => {
    if (!nativeHydratedRef.current) return;
    const bridge = (
      window as unknown as {
        TPTNative?: { syncFloatingTimer?: (json: string) => void };
      }
    ).TPTNative;
    if (typeof bridge?.syncFloatingTimer !== 'function') return;
    bridge.syncFloatingTimer(buildFloatingPayload('appearance'));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isDark, activePalette]);

  // Sync only alert cue changes (sound/haptics) without touching running timer state
  useEffect(() => {
    if (!nativeHydratedRef.current) return;
    const cueSig = `${settings.soundEnabled}|${settings.hapticsEnabled}`;
    if (lastNativeCueRef.current === cueSig) return;
    lastNativeCueRef.current = cueSig;
    const bridge = (
      window as unknown as {
        TPTNative?: { syncFloatingTimer?: (json: string) => void };
      }
    ).TPTNative;
    if (typeof bridge?.syncFloatingTimer !== 'function') return;
    bridge.syncFloatingTimer(buildFloatingPayload('cue'));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [settings.soundEnabled, settings.hapticsEnabled]);

  // Sync explicit React timer state changes to FloatingTimerService
  useEffect(() => {
    if (!nativeHydratedRef.current) return;
    const stateSig = `${timer.config.mode}|${timer.config.targetDurationMs}|${timer.status}|${timer.accumulatedMs}|${timer.anchorTimestamp ?? 0}|${Boolean(timer.overtimeAlerted)}`;
    if (lastNativeStateRef.current === stateSig) return;
    lastNativeStateRef.current = stateSig;
    const bridge = (
      window as unknown as {
        TPTNative?: { syncFloatingTimer?: (json: string) => void };
      }
    ).TPTNative;
    if (typeof bridge?.syncFloatingTimer !== 'function') return;
    bridge.syncFloatingTimer(buildFloatingPayload('state'));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    timer.config.mode,
    timer.config.targetDurationMs,
    timer.status,
    timer.accumulatedMs,
    timer.anchorTimestamp,
    timer.overtimeAlerted,
  ]);

  // Listen for actions from FloatingTimerService (Pause/Resume/Reset/+1m/Alert Cue/Dismiss/Open App/Permission)
  useEffect(() => {
    const onNativeTimerAction = (e: Event) => {
      const detail = (e as CustomEvent<Record<string, unknown>>).detail;
      if (!detail || typeof detail !== 'object') return;
      applyNativeSnapshot(detail);
    };

    const onOpenTimerTab = () => {
      setHistoryOpen(false);
      setThemeMenuOpen(false);
      setActiveTab('timer');
    };

    const onOverlayPermissionChanged = (e: Event) => {
      const granted = Boolean((e as CustomEvent<{ granted?: boolean }>).detail?.granted);
      if (granted) {
        setFloatingActive(true);
        showToast('Floating timer enabled');
      }
    };

    window.addEventListener('tpt:native-timer-action', onNativeTimerAction);
    window.addEventListener('tpt:open-timer-tab', onOpenTimerTab);
    window.addEventListener('tpt:overlay-permission-changed', onOverlayPermissionChanged);
    return () => {
      window.removeEventListener('tpt:native-timer-action', onNativeTimerAction);
      window.removeEventListener('tpt:open-timer-tab', onOpenTimerTab);
      window.removeEventListener('tpt:overlay-permission-changed', onOverlayPermissionChanged);
    };
  }, [applyNativeSnapshot, showToast]);

  const handleToggleFloating = useCallback(() => {
    const bridge = (
      window as unknown as {
        TPTNative?: {
          canDrawOverlays?: () => boolean;
          startFloatingTimer?: (json: string) => boolean;
          stopFloatingTimer?: () => void;
          isOverlayActive?: () => boolean;
        };
      }
    ).TPTNative;

    if (typeof bridge?.startFloatingTimer !== 'function') {
      showToast('Floating timer works in the Android APK');
      return;
    }

    const currentlyActive = Boolean(bridge.isOverlayActive?.() || floatingActive);
    if (currentlyActive) {
      bridge.stopFloatingTimer?.();
      setFloatingActive(false);
      showToast('Floating timer closed');
      return;
    }

    const started = bridge.startFloatingTimer(buildFloatingPayload('state'));
    if (started) {
      setFloatingActive(true);
      showToast('Floating timer enabled');
    } else {
      showToast('Allow "Display over other apps" to enable');
    }
  }, [floatingActive, buildFloatingPayload, showToast]);

  const finishOnboarding = useCallback(() => {
    setTourStep(null);
    try {
      localStorage.setItem(ONBOARDING_KEY, '1');
    } catch {
      // ignore
    }
  }, []);

  const handleNavSwitch = useCallback(
    (tab: AppTab) => {
      setActiveTab(tab);
      if (tourStep === 1 && tab === 'timer') {
        setTourStep(2);
      } else if (tourStep === 2 && tab === 'tally') {
        finishOnboarding();
      }
    },
    [tourStep, finishOnboarding]
  );

  return (
    <div className="min-h-[100dvh] bg-canvas text-ink flex flex-col pt-safe pb-safe overflow-x-clip">
      <div className="w-full max-w-[460px] landscape:max-w-[820px] md:max-w-[680px] lg:max-w-[780px] mx-auto flex-1 flex flex-col px-safe pt-3 sm:pt-5 pb-4 sm:pb-6">
        {/* Top Header: clean text "Tally + Timer" + 3 circular icon buttons */}
        <header className="flex items-center justify-between gap-2 mb-1.5 sm:mb-2 shrink-0">
          <nav
            ref={navSwitcherRef}
            aria-label="Switch page"
            className={`relative flex items-center text-[17px] min-[380px]:text-[19px] sm:text-[21px] tracking-tight leading-none select-none rounded-2xl transition-all shrink-0 ${
              tourStep !== null
                ? 'z-[55] bg-surface px-3 py-2 -mx-3 -my-2 ring-2 ring-accent shadow-2xl'
                : ''
            }`}
          >
            <button
              type="button"
              onClick={() => handleNavSwitch('tally')}
              className={`cursor-pointer whitespace-nowrap transition-colors ${
                activeTab === 'tally'
                  ? 'font-bold text-ink'
                  : 'font-normal text-ink-muted hover:text-ink'
              }`}
            >
              Tally
            </button>
            <span
              aria-hidden="true"
              className="mx-1 sm:mx-1.5 font-bold text-accent"
            >
              +
            </span>
            <button
              type="button"
              onClick={() => handleNavSwitch('timer')}
              className={`cursor-pointer whitespace-nowrap transition-colors ${
                activeTab === 'timer'
                  ? 'font-bold text-ink'
                  : 'font-normal text-ink-muted hover:text-ink'
              }`}
            >
              Timer
            </button>
          </nav>

          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setThemeMenuOpen((prev) => !prev)}
              aria-label="Theme and color palette"
              aria-expanded={themeMenuOpen}
              title="Theme & colors"
              className={`tap-press tpt-float w-10 h-10 sm:w-11 sm:h-11 rounded-full flex items-center justify-center cursor-pointer transition-colors ${
                themeMenuOpen ? 'text-accent' : 'text-ink'
              }`}
            >
              {isDark ? (
                <Sun className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" />
              ) : (
                <Moon className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px] fill-current" />
              )}
            </button>

            <button
              type="button"
              onClick={() =>
                setSettings((prev) => ({
                  ...prev,
                  focusMode: !prev.focusMode,
                }))
              }
              aria-label={settings.focusMode ? 'Show controls' : 'Hide extra controls'}
              title={settings.focusMode ? 'Show controls' : 'Focus mode'}
              className={`tap-press tpt-float w-10 h-10 sm:w-11 sm:h-11 rounded-full flex items-center justify-center cursor-pointer transition-colors ${
                settings.focusMode ? 'text-accent' : 'text-ink'
              }`}
            >
              {settings.focusMode ? (
                <EyeOff className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" />
              ) : (
                <Eye className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" />
              )}
            </button>

            <button
              type="button"
              onClick={() => setHistoryOpen(true)}
              aria-label="Open saved history"
              title="History"
              className="tap-press tpt-float w-10 h-10 sm:w-11 sm:h-11 rounded-full flex items-center justify-center text-ink cursor-pointer"
            >
              <History className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" />
            </button>
          </div>
        </header>

        {/* Strictly 2 Pages: Tally Counter OR Timer */}
        {activeTab === 'tally' ? (
          <TallyPage
            tally={tally}
            elapsedMs={tallyElapsedMs}
            focusMode={settings.focusMode}
            onIncrement={handleIncrement}
            onDecrement={handleDecrement}
            onReset={handleResetTally}
            onSave={handleSaveTally}
            onStepChange={handleStepChange}
            onGoalChange={handleGoalChange}
          />
        ) : (
          <TimerPage
            timer={timer}
            elapsedMs={elapsedMs}
            settings={settings}
            focusMode={settings.focusMode}
            flashToken={flashToken}
            flashLabel={flashLabel}
            onModeChange={handleModeChange}
            onStartPause={handleStartPause}
            onRestart={handleRestartTimer}
            onReset={handleResetTimer}
            onSave={handleSaveTimer}
            onLap={handleLap}
            onClearLaps={handleClearLaps}
            onUpdateConfig={handleUpdateTimerConfig}
            onToggleSound={() =>
              setSettings((prev) => ({ ...prev, soundEnabled: !prev.soundEnabled }))
            }
            onToggleHaptics={() =>
              setSettings((prev) => ({ ...prev, hapticsEnabled: !prev.hapticsEnabled }))
            }
            onCycleAlertCue={() =>
              setSettings((prev) => {
                if (prev.soundEnabled && prev.hapticsEnabled) {
                  return { ...prev, soundEnabled: false, hapticsEnabled: true };
                }
                if (!prev.soundEnabled && prev.hapticsEnabled) {
                  return { ...prev, soundEnabled: false, hapticsEnabled: false };
                }
                return { ...prev, soundEnabled: true, hapticsEnabled: true };
              })
            }
            onToggleMilliseconds={() =>
              setSettings((prev) => ({
                ...prev,
                showMilliseconds: !prev.showMilliseconds,
              }))
            }
            floatingActive={floatingActive}
            onToggleFloating={handleToggleFloating}
          />
        )}
      </div>

      {/* Theme & Color Palette Popover */}
      {themeMenuOpen && (
        <ThemePopover
          isDark={isDark}
          palette={settings.palette}
          onChangeTheme={(mode) =>
            setSettings((prev) => ({ ...prev, theme: mode }))
          }
          onChangePalette={(palette: ColorPaletteId) =>
            setSettings((prev) => ({ ...prev, palette }))
          }
          onClose={() => setThemeMenuOpen(false)}
        />
      )}

      {/* Scoped History Sheet Drawer: Tally-only on Tally page, Timer-only on Timer page */}
      {historyOpen && (
        <HistorySheet
          scope={activeTab}
          records={records}
          onClose={() => setHistoryOpen(false)}
          onDelete={handleDeleteRecord}
          onClearScope={handleClearScopeRecords}
        />
      )}

      {/* First-Launch Interactive Navigation Tutorial */}
      {!showSplash && tourStep !== null && (
        <OnboardingTour
          step={tourStep}
          targetRef={navSwitcherRef}
          onNext={() => {
            setActiveTab('timer');
            setTourStep(2);
          }}
          onFinish={finishOnboarding}
        />
      )}

      {/* Branded Animated Splash Screen */}
      {showSplash && <SplashScreen onDone={() => setShowSplash(false)} />}

      {/* Dismissible PWA Install Banner (Android / Chromium only) */}
      {isInstallable &&
        !isInstalled &&
        !installBannerDismissed &&
        !historyOpen &&
        tourStep === null &&
        !undoToast && (
          <div className="fixed left-4 right-4 sm:left-1/2 sm:right-auto sm:-translate-x-1/2 bottom-[176px] sm:bottom-6 [@media(max-height:500px)]:top-3 [@media(max-height:500px)]:bottom-auto z-40 sm:min-w-[300px] sm:max-w-sm">
            <PWAInstallButton
              variant="banner"
              onDismiss={() => setInstallBannerDismissed(true)}
            />
          </div>
        )}

      {/* Theme-matched Toast with Draining Progress Bar */}
      {undoToast && (
        <div
          key={undoToast.id}
          role="status"
          aria-live="polite"
          className="fixed left-4 right-4 sm:left-1/2 sm:right-auto sm:-translate-x-1/2 bottom-[176px] sm:bottom-6 [@media(max-height:500px)]:top-3 [@media(max-height:500px)]:bottom-auto z-50 sm:min-w-[290px] sm:max-w-sm tpt-float rounded-2xl overflow-hidden shadow-xl"
        >
          <div className="px-4 py-3 flex items-center justify-between gap-3">
            <span className="text-sm font-medium text-ink truncate">
              {undoToast.message}
            </span>
            <div className="flex items-center gap-1.5 shrink-0">
              {undoToast.onUndo && (
                <button
                  type="button"
                  onClick={() => {
                    undoToast.onUndo?.();
                    setUndoToast(null);
                  }}
                  className="h-8 px-2.5 rounded-xl bg-accent-soft text-accent hover:opacity-85 text-xs font-semibold flex items-center gap-1 cursor-pointer"
                >
                  <Undo2 className="w-3.5 h-3.5" />
                  <span>Undo</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => setUndoToast(null)}
                aria-label="Dismiss"
                className="w-8 h-8 flex items-center justify-center rounded-xl text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Draining progress bar */}
          <div className="h-[3px] w-full bg-surface-subtle overflow-hidden">
            <div
              className="h-full w-full bg-accent animate-toast-drain"
              style={{ animationDuration: `${undoToast.durationMs}ms` }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
