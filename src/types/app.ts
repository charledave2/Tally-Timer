export type TimerMode = 'countdown' | 'stopwatch';
export type TimerStatus = 'idle' | 'running' | 'paused' | 'completed';
export type SoundProfile = 'chime' | 'pulse' | 'bell' | 'click';
export type ThemePreference = 'light' | 'dark' | 'system';
export type ColorPaletteId = 'signal' | 'cobalt' | 'emerald' | 'violet' | 'rose' | 'teal';
export type AppTab = 'tally' | 'timer';

export interface TallyState {
  count: number;
  step: number; // 1, 5, 10
  goal: number | null;
  startedAt: number | null; // Date.now() when user starts counting
  lastUpdatedAt: number | null;
}

export interface LapEntry {
  id: string;
  index: number;
  splitMs: number;
  deltaMs: number;
  timestamp: number;
}

export interface TimerConfig {
  mode: TimerMode;
  targetDurationMs: number; // for countdown
  intervalCueMs: number; // optional periodic alert (0 = off)
}

export interface TimerState {
  config: TimerConfig;
  status: TimerStatus;
  anchorTimestamp: number | null; // Date.now() when started/resumed
  accumulatedMs: number; // elapsed banked before current segment
  lastIntervalCueIndex: number; // prevents duplicate periodic alerts
  overtimeAlerted?: boolean; // prevents duplicate complete alert when countdown enters overtime
  laps: LapEntry[]; // stopwatch only
}

export type TallyCategory = 'Event' | 'Inventory' | 'Workout' | 'Habit' | 'Other';

export interface SavedRecord {
  id: string;
  kind: 'tally' | 'countdown' | 'stopwatch';
  timestamp: number;
  count?: number;
  goal?: number | null;
  durationMs?: number;
  targetDurationMs?: number; // original countdown duration
  overtimeMs?: number; // time elapsed past countdown target
  lapCount?: number;
  title?: string;
  category?: TallyCategory;
  note?: string;
}

export interface TallySavePayload {
  title: string;
  category: TallyCategory;
  note: string;
}

export interface AppSettings {
  theme: ThemePreference;
  palette: ColorPaletteId;
  soundEnabled: boolean;
  soundProfile: SoundProfile;
  volume: number;
  hapticsEnabled: boolean;
  tapSoundEnabled: boolean;
  visualFlashEnabled: boolean;
  showMilliseconds: boolean;
  focusMode: boolean;
}

export interface UndoPayload {
  id: number;
  message: string;
  durationMs: number;
  onUndo?: () => void;
}
