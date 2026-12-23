import type { TimerConfig, TimerState } from '../types/app';

export function formatClock(
  ms: number,
  options?: { showMs?: boolean; forceHours?: boolean }
): string {
  const clamped = Math.max(0, Math.floor(ms));
  const totalSeconds = Math.floor(clamped / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const centiseconds = Math.floor((clamped % 1000) / 10);

  const hh = String(hours).padStart(2, '0');
  const mm = String(minutes).padStart(2, '0');
  const ss = String(seconds).padStart(2, '0');
  const cs = String(centiseconds).padStart(2, '0');

  const base = hours > 0 || options?.forceHours ? `${hh}:${mm}:${ss}` : `${mm}:${ss}`;
  return options?.showMs ? `${base}.${cs}` : base;
}

export function formatDurationCompact(ms: number): string {
  const totalSeconds = Math.max(0, Math.round(ms / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;

  if (hours > 0) {
    return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  }
  if (minutes > 0) {
    return seconds > 0 ? `${minutes}m ${seconds}s` : `${minutes}m`;
  }
  return `${seconds}s`;
}

export function getTimerElapsedMs(timer: TimerState, nowMs: number = Date.now()): number {
  if (timer.status === 'running' && timer.anchorTimestamp !== null) {
    return Math.max(0, timer.accumulatedMs + (nowMs - timer.anchorTimestamp));
  }
  return Math.max(0, timer.accumulatedMs);
}

export function formatDateShort(timestamp: number): string {
  const date = new Date(timestamp);
  const now = new Date();
  const sameDay =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate();

  const time = date.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });

  if (sameDay) {
    return `Today, ${time}`;
  }
  return `${date.toLocaleDateString([], { month: 'short', day: 'numeric' })}, ${time}`;
}

export function describeTimerConfig(config: TimerConfig): string {
  if (config.mode === 'countdown') {
    const cue =
      config.intervalCueMs > 0 ? ` · Alert every ${formatDurationCompact(config.intervalCueMs)}` : '';
    return `Countdown · ${formatDurationCompact(config.targetDurationMs)}${cue}`;
  }
  const cue =
    config.intervalCueMs > 0 ? ` · Alert every ${formatDurationCompact(config.intervalCueMs)}` : '';
  return `Stopwatch${cue}`;
}
