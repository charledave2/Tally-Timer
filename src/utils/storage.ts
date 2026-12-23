import type { AppSettings, SavedRecord, TallyState, TimerState } from '../types/app';

const STORAGE_KEYS = {
  tally: 'tpt_single_tally_v1',
  timer: 'tpt_timer_state_v2',
  records: 'tpt_saved_records_v1',
  settings: 'tpt_settings_v2',
  themeBoot: 'tpt_theme_v1',
  paletteBoot: 'tpt_palette_v1',
} as const;

export const DEFAULT_SETTINGS: AppSettings = {
  theme: 'light',
  palette: 'signal',
  soundEnabled: true,
  soundProfile: 'chime',
  volume: 0.75,
  hapticsEnabled: true,
  tapSoundEnabled: false,
  visualFlashEnabled: true,
  showMilliseconds: false,
  focusMode: false,
};

export const DEFAULT_TALLY: TallyState = {
  count: 0,
  step: 1,
  goal: null,
  startedAt: null,
  lastUpdatedAt: null,
};

export const DEFAULT_TIMER_STATE: TimerState = {
  config: {
    mode: 'countdown',
    targetDurationMs: 3 * 60 * 1000,
    intervalCueMs: 0,
  },
  status: 'idle',
  anchorTimestamp: null,
  accumulatedMs: 0,
  lastIntervalCueIndex: 0,
  overtimeAlerted: false,
  laps: [],
};

function safeRead<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function safeWrite<T>(key: string, value: T): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // ignore storage quota errors
  }
}

export function loadSettings(): AppSettings {
  const stored = safeRead<Partial<AppSettings>>(STORAGE_KEYS.settings, {});
  const validPalettes = ['signal', 'cobalt', 'emerald', 'violet', 'rose', 'teal'];
  const palette = validPalettes.includes(stored.palette as string)
    ? stored.palette!
    : DEFAULT_SETTINGS.palette;
  return { ...DEFAULT_SETTINGS, ...stored, palette };
}

export function saveSettings(settings: AppSettings): void {
  safeWrite(STORAGE_KEYS.settings, settings);
  try {
    localStorage.setItem(STORAGE_KEYS.themeBoot, settings.theme);
    localStorage.setItem(STORAGE_KEYS.paletteBoot, settings.palette);
  } catch {
    // ignore
  }
}

export function loadTally(): TallyState {
  const stored = safeRead<Partial<TallyState> | null>(STORAGE_KEYS.tally, null);
  if (!stored) return { ...DEFAULT_TALLY };
  const safeStep = stored.step === 5 || stored.step === 10 ? stored.step : 1;
  return {
    count: typeof stored.count === 'number' && stored.count >= 0 ? stored.count : 0,
    step: safeStep,
    goal: typeof stored.goal === 'number' && stored.goal > 0 ? stored.goal : null,
    startedAt: typeof stored.startedAt === 'number' ? stored.startedAt : null,
    lastUpdatedAt: typeof stored.lastUpdatedAt === 'number' ? stored.lastUpdatedAt : null,
  };
}

export function saveTally(tally: TallyState): void {
  safeWrite(STORAGE_KEYS.tally, tally);
}

export function loadTimerState(): TimerState {
  const stored = safeRead<Partial<TimerState> | null>(STORAGE_KEYS.timer, null);
  if (!stored) {
    return {
      ...DEFAULT_TIMER_STATE,
      config: { ...DEFAULT_TIMER_STATE.config },
      laps: [],
    };
  }
  const safeMode = stored.config?.mode === 'stopwatch' ? 'stopwatch' : 'countdown';
  return {
    ...DEFAULT_TIMER_STATE,
    ...stored,
    config: {
      ...DEFAULT_TIMER_STATE.config,
      ...(stored.config || {}),
      mode: safeMode,
    },
    laps: safeMode === 'stopwatch' && Array.isArray(stored.laps) ? stored.laps : [],
  };
}

export function saveTimerState(timer: TimerState): void {
  safeWrite(STORAGE_KEYS.timer, timer);
}

export function loadRecords(): SavedRecord[] {
  const stored = safeRead<SavedRecord[]>(STORAGE_KEYS.records, []);
  return Array.isArray(stored) ? stored : [];
}

export function saveRecords(records: SavedRecord[]): void {
  safeWrite(STORAGE_KEYS.records, records);
}
