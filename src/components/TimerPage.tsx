import { useState } from 'react';
import {
  Bell,
  BellOff,
  Flag,
  Pause,
  PictureInPicture2,
  Play,
  RotateCcw,
  Save,
  SlidersHorizontal,
  Vibrate,
  X,
} from 'lucide-react';
import type {
  AppSettings,
  TimerConfig,
  TimerMode,
  TimerState,
} from '../types/app';
import { formatClock } from '../utils/time';

interface TimerPageProps {
  timer: TimerState;
  elapsedMs: number;
  settings: AppSettings;
  focusMode: boolean;
  flashToken: number;
  flashLabel: string | null;
  onModeChange: (mode: TimerMode) => void;
  onStartPause: () => void;
  onRestart: () => void;
  onReset: () => void;
  onSave: () => void;
  onLap: () => void;
  onClearLaps: () => void;
  onUpdateConfig: (patch: Partial<TimerConfig>) => void;
  onToggleSound: () => void;
  onToggleHaptics: () => void;
  onCycleAlertCue: () => void;
  onToggleMilliseconds: () => void;
  floatingActive: boolean;
  onToggleFloating: () => void;
}

const MODE_OPTIONS: { id: TimerMode; label: string }[] = [
  { id: 'countdown', label: 'Countdown' },
  { id: 'stopwatch', label: 'Stopwatch' },
];

const QUICK_DURATIONS = [
  { label: '1m', ms: 60_000 },
  { label: '3m', ms: 180_000 },
  { label: '5m', ms: 300_000 },
  { label: '10m', ms: 600_000 },
  { label: '25m', ms: 1_500_000 },
];

const QUICK_CUES = [
  { label: 'Off', ms: 0 },
  { label: '15s', ms: 15_000 },
  { label: '30s', ms: 30_000 },
  { label: '60s', ms: 60_000 },
];

function clampInt(val: string, min: number, max: number, fallback: number): number {
  if (!val.trim()) return fallback;
  const parsed = Number.parseInt(val, 10);
  if (Number.isNaN(parsed)) return fallback;
  return Math.max(min, Math.min(max, parsed));
}

function splitDuration(ms: number): { mins: string; secs: string } {
  const totalSecs = Math.max(0, Math.round(ms / 1000));
  return {
    mins: String(Math.floor(totalSecs / 60)),
    secs: String(totalSecs % 60).padStart(2, '0'),
  };
}

export function TimerPage({
  timer,
  elapsedMs,
  settings,
  focusMode,
  flashToken,
  flashLabel,
  onModeChange,
  onStartPause,
  onRestart,
  onReset,
  onSave,
  onLap,
  onClearLaps,
  onUpdateConfig,
  onToggleSound,
  onToggleHaptics,
  onCycleAlertCue,
  onToggleMilliseconds,
  floatingActive,
  onToggleFloating,
}: TimerPageProps) {
  const [configOpen, setConfigOpen] = useState(false);
  const [minsText, setMinsText] = useState(() => splitDuration(timer.config.targetDurationMs).mins);
  const [secsText, setSecsText] = useState(() => splitDuration(timer.config.targetDurationMs).secs);

  const openConfig = () => {
    const { mins, secs } = splitDuration(timer.config.targetDurationMs);
    setMinsText(mins);
    setSecsText(secs);
    setConfigOpen(true);
  };

  const commitDuration = (nextMinsStr: string, nextSecsStr: string) => {
    const mins = clampInt(nextMinsStr, 0, 180, 0);
    const secs = clampInt(nextSecsStr, 0, 59, 0);
    const totalMs = (mins * 60 + secs) * 1000;
    onUpdateConfig({ targetDurationMs: Math.max(1000, totalMs) });
  };

  const handleCloseConfig = () => {
    if (!isStopwatch) {
      commitDuration(minsText, secsText);
    }
    setConfigOpen(false);
  };

  const { config, status } = timer;
  const isRunning = status === 'running';
  const isCompleted = status === 'completed';
  const isStopwatch = config.mode === 'stopwatch';
  const isOvertime =
    !isStopwatch && status !== 'idle' && elapsedMs >= config.targetDurationMs;
  const overtimeMs = isOvertime
    ? Math.max(0, elapsedMs - config.targetDurationMs)
    : 0;

  const displayMs = isStopwatch
    ? elapsedMs
    : isOvertime
    ? overtimeMs
    : Math.max(0, config.targetDurationMs - elapsedMs);

  const progressRatio = isStopwatch
    ? (elapsedMs % (config.intervalCueMs > 0 ? config.intervalCueMs : 60_000)) /
      (config.intervalCueMs > 0 ? config.intervalCueMs : 60_000)
    : isOvertime
    ? 1
    : config.targetDurationMs > 0
    ? Math.max(0, Math.min(1, displayMs / config.targetDurationMs))
    : 0;

  const statusText =
    flashLabel ||
    (isOvertime
      ? status === 'paused'
        ? 'Overtime · Paused'
        : 'Overtime'
      : isCompleted
      ? 'Completed'
      : isRunning
      ? isStopwatch
        ? 'Running'
        : 'Remaining'
      : status === 'paused'
      ? 'Paused'
      : isStopwatch
      ? 'Stopwatch'
      : 'Countdown');

  const clockSizeClass =
    displayMs >= 3_600_000 || settings.showMilliseconds || isOvertime
      ? 'text-[clamp(2.35rem,11vw,4rem)] landscape:text-[clamp(2rem,8.5vh,3.75rem)]'
      : 'text-[clamp(3.6rem,18vw,6rem)] landscape:text-[clamp(3rem,13vh,5.25rem)]';

  return (
    <div className="relative flex-1 flex flex-col justify-between min-h-0">
      {/* Subtle full-canvas flash overlay on alert / overtime */}
      {settings.visualFlashEnabled && flashToken > 0 && (
        <div
          key={flashToken}
          aria-hidden="true"
          className={`pointer-events-none fixed inset-0 z-20 ring-4 ring-inset animate-alert-flash ${
            isOvertime
              ? 'ring-red-500/70 bg-red-500/8'
              : 'ring-accent/60 bg-accent/5'
          }`}
        />
      )}

      {/* Sub-header row: Floating pop-out button + Set time / Alerts chip on right */}
      {!focusMode ? (
        <div className="flex items-center justify-end gap-2 pt-0.5 sm:pt-1 shrink-0">
          <button
            type="button"
            onClick={onToggleFloating}
            aria-label={floatingActive ? 'Hide floating timer' : 'Open floating timer'}
            aria-pressed={floatingActive}
            title={floatingActive ? 'Hide floating timer' : 'Floating timer'}
            className={`tap-press tpt-float w-[36px] h-[36px] sm:w-[38px] sm:h-[38px] rounded-full flex items-center justify-center cursor-pointer transition-colors shrink-0 ${
              floatingActive ? 'text-accent ring-2 ring-accent/35' : 'text-ink-muted hover:text-ink'
            }`}
          >
            <PictureInPicture2 className="w-[15px] h-[15px] sm:w-4 sm:h-4" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={openConfig}
            className="tap-press tpt-float min-h-[36px] sm:min-h-[38px] px-3 sm:px-3.5 rounded-full flex items-center gap-1.5 sm:gap-2 text-xs font-medium text-ink-muted hover:text-ink cursor-pointer whitespace-nowrap"
          >
            <SlidersHorizontal className="w-3.5 h-3.5 text-ink-muted" />
            <span>{isStopwatch ? 'Alerts' : 'Set time'}</span>
          </button>
        </div>
      ) : (
        <div className="h-[24px] sm:h-[38px] shrink-0" aria-hidden="true" />
      )}

      {/* Adaptive body: vertical stack in portrait, balanced 2-column in landscape */}
      <div className="flex-1 flex flex-col justify-between landscape:grid landscape:grid-cols-12 landscape:items-center landscape:gap-8 min-h-0">
        {/* Focal clock + progress bar + mode pill */}
        <div className="flex-1 flex flex-col items-center justify-center py-4 sm:py-8 landscape:py-2 landscape:col-span-6 min-h-0 min-w-0">
          <span
            className={`inline-flex items-center gap-1.5 text-xs font-medium tracking-wide mb-2 sm:mb-3 ${
              isOvertime
                ? 'text-red-600 dark:text-red-400 font-semibold'
                : isCompleted
                ? 'text-accent'
                : 'text-ink-muted'
            }`}
          >
            {isOvertime && (
              <span
                aria-hidden="true"
                className={`w-1.5 h-1.5 rounded-full bg-red-500 ${
                  isRunning ? 'animate-pulse' : ''
                }`}
              />
            )}
            <span>{statusText}</span>
          </span>

          <button
            type="button"
            onClick={() => {
              if (!isStopwatch && !isRunning) openConfig();
            }}
            className={`font-bold tabular-nums leading-none tracking-tight select-none transition-colors ${
              isOvertime ? 'text-red-600 dark:text-red-400' : 'text-ink'
            } ${
              !isStopwatch && !isRunning ? 'cursor-pointer hover:opacity-80' : 'cursor-default'
            } ${clockSizeClass}`}
          >
            {isOvertime ? '+' : ''}
            {formatClock(displayMs, { showMs: settings.showMilliseconds })}
          </button>

          <div className="mt-4 sm:mt-5 w-44 sm:w-56 h-1.5 rounded-full bg-surface-subtle overflow-hidden">
            <div
              className={`h-full rounded-full transition-[width,background-color] duration-100 ease-linear ${
                isOvertime ? 'bg-red-500' : 'bg-accent'
              }`}
              style={{ width: `${Math.round(progressRatio * 100)}%` }}
            />
          </div>

          {isOvertime && (
            <span className="mt-2 text-[11px] font-mono tabular-nums text-ink-muted">
              Set {formatClock(config.targetDurationMs)}
            </span>
          )}

          {!focusMode && (
            <div
              role="tablist"
              aria-label="Timer mode"
              className="tpt-float mt-6 sm:mt-8 landscape:mt-5 p-1.5 rounded-full inline-flex items-center gap-1"
            >
              {MODE_OPTIONS.map((option) => {
                const active = config.mode === option.id;
                return (
                  <button
                    key={option.id}
                    role="tab"
                    type="button"
                    aria-selected={active}
                    onClick={() => onModeChange(option.id)}
                    className={`tap-press h-10 px-4 sm:px-5 rounded-full text-xs sm:text-sm font-medium whitespace-nowrap cursor-pointer transition-colors ${
                      active
                        ? 'bg-accent text-white shadow-sm'
                        : 'text-ink-muted hover:text-ink'
                    }`}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>
          )}

          {/* Stopwatch Laps (portrait below mode pill) */}
          {isStopwatch && timer.laps.length > 0 && !focusMode && (
            <div className="mt-5 w-full max-w-sm landscape:hidden">
              <div className="flex items-center justify-between px-2 mb-1.5">
                <span className="text-xs font-medium text-ink-muted">
                  Laps ({timer.laps.length})
                </span>
                <button
                  type="button"
                  onClick={onClearLaps}
                  className="text-xs font-medium text-ink-muted hover:text-ink cursor-pointer"
                >
                  Clear
                </button>
              </div>
              <div className="tpt-float rounded-2xl max-h-36 overflow-y-auto divide-y divide-hairline px-4">
                {timer.laps.map((lap) => (
                  <div
                    key={lap.id}
                    className="flex items-center justify-between py-2 text-sm tabular-nums gap-3"
                  >
                    <span className="text-xs text-ink-muted w-12 shrink-0">
                      Lap {lap.index}
                    </span>
                    <span className="font-mono text-xs text-ink-muted">
                      +{formatClock(lap.deltaMs, { showMs: true })}
                    </span>
                    <span className="font-mono font-semibold text-ink ml-auto">
                      {formatClock(lap.splitMs, { showMs: true })}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Action Dock (+ compact scrollable laps in landscape) */}
        <div className="pb-1 sm:pb-4 landscape:pb-0 landscape:col-span-6 flex flex-col gap-2.5 sm:gap-3 w-full">
          {/* Stopwatch Laps (landscape right column above controls) */}
          {isStopwatch && timer.laps.length > 0 && !focusMode && (
            <div className="hidden landscape:block mb-0.5">
              <div className="flex items-center justify-between px-1.5 mb-1">
                <span className="text-[11px] font-medium text-ink-muted">
                  Laps ({timer.laps.length})
                </span>
                <button
                  type="button"
                  onClick={onClearLaps}
                  className="text-[11px] font-medium text-ink-muted hover:text-ink cursor-pointer"
                >
                  Clear
                </button>
              </div>
              <div className="tpt-float rounded-2xl max-h-24 overflow-y-auto divide-y divide-hairline px-3">
                {timer.laps.map((lap) => (
                  <div
                    key={lap.id}
                    className="flex items-center justify-between py-1.5 text-xs tabular-nums gap-2"
                  >
                    <span className="text-ink-muted w-11 shrink-0">
                      Lap {lap.index}
                    </span>
                    <span className="font-mono text-ink-muted">
                      +{formatClock(lap.deltaMs, { showMs: true })}
                    </span>
                    <span className="font-mono font-semibold text-ink ml-auto">
                      {formatClock(lap.splitMs, { showMs: true })}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {!focusMode && (
            <div
              className={`grid gap-2 sm:gap-3 ${
                isOvertime ? 'grid-cols-3' : 'grid-cols-2'
              }`}
            >
              <button
                type="button"
                onClick={onReset}
                disabled={elapsedMs === 0 && status === 'idle'}
                className="tap-press tpt-float h-[48px] sm:h-[52px] rounded-2xl flex items-center justify-center gap-1.5 sm:gap-2 text-xs sm:text-sm font-medium text-ink disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
              >
                <RotateCcw className="w-[16px] h-[16px] sm:w-[17px] sm:h-[17px] text-ink-muted shrink-0" />
                <span>Reset</span>
              </button>

              {isOvertime && (
                <button
                  type="button"
                  onClick={onRestart}
                  className="tap-press tpt-float h-[48px] sm:h-[52px] rounded-2xl flex items-center justify-center gap-1.5 sm:gap-2 text-xs sm:text-sm font-medium text-ink cursor-pointer"
                >
                  <Play className="w-[15px] h-[15px] sm:w-[16px] sm:h-[16px] text-ink-muted fill-current shrink-0" />
                  <span>Restart</span>
                </button>
              )}

              <button
                type="button"
                onClick={onSave}
                disabled={elapsedMs === 0 && status === 'idle'}
                className={`tap-press tpt-float h-[48px] sm:h-[52px] rounded-2xl flex items-center justify-center gap-1.5 sm:gap-2 text-xs sm:text-sm font-medium disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer ${
                  isOvertime ? 'text-red-600 dark:text-red-400 font-semibold' : 'text-ink'
                }`}
              >
                <Save
                  className={`w-[16px] h-[16px] sm:w-[17px] sm:h-[17px] shrink-0 ${
                    isOvertime ? 'text-red-500' : 'text-accent'
                  }`}
                />
                <span>Save</span>
              </button>
            </div>
          )}

          <div className="grid grid-cols-[88px_1fr] min-[380px]:grid-cols-[106px_1fr] sm:grid-cols-[124px_1fr] gap-2.5 sm:gap-3">
            {isStopwatch ? (
              <button
                type="button"
                onClick={onLap}
                disabled={elapsedMs === 0 && status === 'idle'}
                aria-label="Record lap"
                className="tap-press tpt-float h-[76px] sm:h-[92px] landscape:h-[88px] rounded-[24px] sm:rounded-[26px] flex flex-col items-center justify-center gap-1 text-ink disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
              >
                <Flag className="w-5 h-5 sm:w-6 sm:h-6" />
                <span className="text-xs font-medium">Lap</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={onCycleAlertCue}
                aria-label="Cycle alert cue mode"
                className="tap-press tpt-float h-[76px] sm:h-[92px] landscape:h-[88px] rounded-[24px] sm:rounded-[26px] flex flex-col items-center justify-center gap-1 text-ink cursor-pointer"
              >
                {settings.soundEnabled && settings.hapticsEnabled ? (
                  <Bell className="w-5 h-5 sm:w-6 sm:h-6 text-accent" />
                ) : settings.soundEnabled ? (
                  <Bell className="w-5 h-5 sm:w-6 sm:h-6" />
                ) : settings.hapticsEnabled ? (
                  <Vibrate className="w-5 h-5 sm:w-6 sm:h-6 text-accent" />
                ) : (
                  <BellOff className="w-5 h-5 sm:w-6 sm:h-6 text-ink-muted" />
                )}
                <span className="text-[11px] sm:text-xs font-medium text-ink-muted">
                  {settings.soundEnabled && settings.hapticsEnabled
                    ? 'Sound+Vib'
                    : settings.soundEnabled
                    ? 'Sound'
                    : settings.hapticsEnabled
                    ? 'Vibrate'
                    : 'Silent'}
                </span>
              </button>
            )}

            <button
              type="button"
              onClick={onStartPause}
              aria-label={isRunning ? 'Pause timer' : 'Start timer'}
              className={`tap-press h-[76px] sm:h-[92px] landscape:h-[88px] rounded-[24px] sm:rounded-[26px] flex items-center justify-center gap-2 text-base sm:text-lg font-semibold cursor-pointer transition-colors ${
                isRunning
                  ? 'bg-ink text-canvas shadow-lg'
                  : 'tpt-accent-btn'
              }`}
            >
              {isRunning ? (
                <>
                  <Pause className="w-5 h-5 sm:w-6 sm:h-6" />
                  <span>Pause</span>
                </>
              ) : (
                <>
                  <Play className="w-5 h-5 sm:w-6 sm:h-6 fill-current" />
                  <span>
                    {isCompleted ? 'Restart' : status === 'paused' ? 'Resume' : 'Start'}
                  </span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Time & Alerts Sheet */}
      {configOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="timer-config-title"
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-xs p-0 sm:p-4"
        >
          <div className="w-full sm:max-w-sm max-h-[90dvh] overflow-y-auto bg-surface rounded-t-3xl sm:rounded-3xl p-5 sm:p-6 shadow-2xl border border-hairline flex flex-col gap-4 sm:gap-5">
            <div className="sm:hidden w-10 h-1 rounded-full bg-surface-subtle mx-auto -mt-2 mb-0" />

            <div className="flex items-center justify-between">
              <h2 id="timer-config-title" className="text-base font-semibold text-ink">
                {isStopwatch ? 'Stopwatch options' : 'Set countdown time'}
              </h2>
              <button
                type="button"
                onClick={handleCloseConfig}
                aria-label="Close"
                className="w-9 h-9 rounded-full flex items-center justify-center text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {!isStopwatch && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <label className="flex flex-col gap-1.5 text-xs text-ink-muted">
                    <span>Minutes</span>
                    <input
                      type="text"
                      inputMode="numeric"
                      pattern="[0-9]*"
                      maxLength={3}
                      placeholder="0"
                      value={minsText}
                      onFocus={(e) => e.currentTarget.select()}
                      onChange={(e) => {
                        const clean = e.target.value.replace(/\D/g, '').slice(0, 3);
                        setMinsText(clean);
                        if (clean !== '' || secsText !== '') {
                          commitDuration(clean, secsText);
                        }
                      }}
                      onBlur={() => {
                        const safe = clampInt(minsText, 0, 180, 0);
                        setMinsText(String(safe));
                        commitDuration(String(safe), secsText);
                      }}
                      className="h-14 px-3 rounded-2xl bg-surface-subtle text-ink text-center font-mono text-2xl font-bold tabular-nums focus:outline-none focus:ring-2 focus:ring-accent"
                    />
                  </label>

                  <label className="flex flex-col gap-1.5 text-xs text-ink-muted">
                    <span>Seconds</span>
                    <input
                      type="text"
                      inputMode="numeric"
                      pattern="[0-9]*"
                      maxLength={2}
                      placeholder="00"
                      value={secsText}
                      onFocus={(e) => e.currentTarget.select()}
                      onChange={(e) => {
                        const clean = e.target.value.replace(/\D/g, '').slice(0, 2);
                        setSecsText(clean);
                        if (minsText !== '' || clean !== '') {
                          commitDuration(minsText, clean);
                        }
                      }}
                      onBlur={() => {
                        const safe = clampInt(secsText, 0, 59, 0);
                        setSecsText(String(safe).padStart(2, '0'));
                        commitDuration(minsText, String(safe));
                      }}
                      className="h-14 px-3 rounded-2xl bg-surface-subtle text-ink text-center font-mono text-2xl font-bold tabular-nums focus:outline-none focus:ring-2 focus:ring-accent"
                    />
                  </label>
                </div>

                <div className="flex flex-wrap gap-2 justify-center">
                  {QUICK_DURATIONS.map((q) => (
                    <button
                      key={q.ms}
                      type="button"
                      onClick={() => {
                        const next = splitDuration(q.ms);
                        setMinsText(next.mins);
                        setSecsText(next.secs);
                        onUpdateConfig({ targetDurationMs: q.ms });
                      }}
                      className={`h-9 px-3.5 rounded-full text-xs font-medium cursor-pointer transition-colors ${
                        config.targetDurationMs === q.ms
                          ? 'bg-accent text-white'
                          : 'bg-surface-subtle text-ink-muted hover:text-ink'
                      }`}
                    >
                      {q.label}
                    </button>
                  ))}
                </div>
              </>
            )}

            <div className="space-y-2">
              <div className="text-xs text-ink-muted">Periodic alert cue</div>
              <div className="grid grid-cols-4 gap-2">
                {QUICK_CUES.map((cue) => (
                  <button
                    key={cue.ms}
                    type="button"
                    onClick={() => onUpdateConfig({ intervalCueMs: cue.ms })}
                    className={`h-10 rounded-xl text-xs font-medium cursor-pointer transition-colors ${
                      config.intervalCueMs === cue.ms
                        ? 'bg-ink text-canvas'
                        : 'bg-surface-subtle text-ink-muted hover:text-ink'
                    }`}
                  >
                    {cue.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between pt-1 border-t border-hairline">
              <span className="text-sm text-ink">Sound alerts</span>
              <button
                type="button"
                role="switch"
                aria-checked={settings.soundEnabled}
                onClick={onToggleSound}
                className={`relative w-12 h-7 rounded-full transition-colors cursor-pointer ${
                  settings.soundEnabled ? 'bg-accent' : 'bg-surface-subtle'
                }`}
              >
                <span
                  className={`absolute top-1 left-1 w-5 h-5 rounded-full bg-white shadow-xs transition-transform ${
                    settings.soundEnabled ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-sm text-ink">Vibration alerts</span>
              <button
                type="button"
                role="switch"
                aria-checked={settings.hapticsEnabled}
                onClick={onToggleHaptics}
                className={`relative w-12 h-7 rounded-full transition-colors cursor-pointer ${
                  settings.hapticsEnabled ? 'bg-accent' : 'bg-surface-subtle'
                }`}
              >
                <span
                  className={`absolute top-1 left-1 w-5 h-5 rounded-full bg-white shadow-xs transition-transform ${
                    settings.hapticsEnabled ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-sm text-ink">Show centiseconds</span>
              <button
                type="button"
                role="switch"
                aria-checked={settings.showMilliseconds}
                onClick={onToggleMilliseconds}
                className={`relative w-12 h-7 rounded-full transition-colors cursor-pointer ${
                  settings.showMilliseconds ? 'bg-accent' : 'bg-surface-subtle'
                }`}
              >
                <span
                  className={`absolute top-1 left-1 w-5 h-5 rounded-full bg-white shadow-xs transition-transform ${
                    settings.showMilliseconds ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            <button
              type="button"
              onClick={handleCloseConfig}
              className="h-12 w-full rounded-2xl bg-accent hover:bg-accent-hover text-white text-sm font-semibold cursor-pointer"
            >
              Done
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
