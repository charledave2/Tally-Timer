import type { AppSettings, SoundProfile } from '../types/app';

let audioCtx: AudioContext | null = null;

function getAudioContext(): AudioContext | null {
  if (typeof window === 'undefined') return null;
  if (!audioCtx) {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return null;
    audioCtx = new Ctx();
  }
  if (audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

export function primeAudioContext(): void {
  getAudioContext();
}

export type AlertCueType = 'tap' | 'decrement' | 'interval' | 'work' | 'rest' | 'complete' | 'target';

function playTone(
  ctx: AudioContext,
  frequency: number,
  durationSec: number,
  volume: number,
  wave: OscillatorType,
  startOffsetSec = 0,
  endFrequency?: number
): void {
  const now = ctx.currentTime + startOffsetSec;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();

  osc.type = wave;
  osc.frequency.setValueAtTime(frequency, now);
  if (endFrequency) {
    osc.frequency.exponentialRampToValueAtTime(Math.max(40, endFrequency), now + durationSec);
  }

  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.linearRampToValueAtTime(Math.max(0.001, Math.min(0.6, volume)), now + 0.012);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + durationSec);

  osc.connect(gain);
  gain.connect(ctx.destination);

  osc.start(now);
  osc.stop(now + durationSec + 0.03);
}

export function triggerHaptic(pattern: number | number[], enabled: boolean, cueType?: AlertCueType): void {
  if (!enabled) return;
  if (typeof window !== 'undefined') {
    const nativeBridge = (
      window as unknown as {
        TPTNative?: { haptic?: (kind: string) => void };
      }
    ).TPTNative;
    if (typeof nativeBridge?.haptic === 'function') {
      try {
        nativeBridge.haptic(cueType ?? 'tap');
        return;
      } catch {
        // Fall through to Web Vibration API
      }
    }
  }
  if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') {
    try {
      navigator.vibrate(pattern);
    } catch {
      // Ignore if blocked by browser policy
    }
  }
}

export function playCueSound(
  type: AlertCueType,
  profile: SoundProfile,
  volume: number
): void {
  const ctx = getAudioContext();
  if (!ctx || volume <= 0.01) return;

  const v = Math.max(0.05, Math.min(1, volume)) * 0.35;

  if (type === 'tap') {
    if (profile === 'click') {
      playTone(ctx, 1180, 0.038, v * 0.55, 'triangle', 0, 740);
    } else {
      playTone(ctx, 640, 0.045, v * 0.45, 'sine', 0, 520);
    }
    return;
  }

  if (type === 'decrement') {
    playTone(ctx, 420, 0.045, v * 0.38, 'sine', 0, 320);
    return;
  }

  if (type === 'interval' || type === 'work') {
    switch (profile) {
      case 'bell':
        playTone(ctx, 880, 0.38, v * 0.85, 'sine');
        playTone(ctx, 1760, 0.22, v * 0.25, 'sine');
        break;
      case 'pulse':
        playTone(ctx, 784, 0.09, v * 0.9, 'triangle', 0);
        playTone(ctx, 1046, 0.12, v * 0.9, 'triangle', 0.12);
        break;
      case 'click':
        playTone(ctx, 1320, 0.06, v * 0.9, 'square', 0);
        playTone(ctx, 1320, 0.06, v * 0.9, 'square', 0.11);
        break;
      case 'chime':
      default:
        playTone(ctx, 659.25, 0.18, v * 0.85, 'sine', 0);
        playTone(ctx, 987.77, 0.26, v * 0.75, 'sine', 0.1);
        break;
    }
    return;
  }

  if (type === 'rest') {
    if (profile === 'pulse') {
      playTone(ctx, 659.25, 0.1, v * 0.85, 'triangle', 0);
      playTone(ctx, 493.88, 0.14, v * 0.85, 'triangle', 0.12);
    } else if (profile === 'bell') {
      playTone(ctx, 523.25, 0.42, v * 0.8, 'sine');
    } else if (profile === 'click') {
      playTone(ctx, 660, 0.09, v * 0.85, 'square');
    } else {
      playTone(ctx, 587.33, 0.18, v * 0.78, 'sine', 0);
      playTone(ctx, 440, 0.28, v * 0.65, 'sine', 0.11);
    }
    return;
  }

  if (type === 'target') {
    playTone(ctx, 523.25, 0.14, v * 0.8, 'sine', 0);
    playTone(ctx, 659.25, 0.14, v * 0.8, 'sine', 0.1);
    playTone(ctx, 1046.5, 0.34, v * 0.85, 'sine', 0.2);
    return;
  }

  // complete
  if (profile === 'pulse') {
    playTone(ctx, 784, 0.12, v, 'triangle', 0);
    playTone(ctx, 987.77, 0.12, v, 'triangle', 0.14);
    playTone(ctx, 1318.5, 0.32, v, 'triangle', 0.28);
  } else if (profile === 'bell') {
    playTone(ctx, 784, 0.45, v, 'sine', 0);
    playTone(ctx, 1174.66, 0.6, v * 0.9, 'sine', 0.18);
  } else if (profile === 'click') {
    playTone(ctx, 1046.5, 0.08, v, 'square', 0);
    playTone(ctx, 1046.5, 0.08, v, 'square', 0.13);
    playTone(ctx, 1568, 0.22, v, 'square', 0.26);
  } else {
    playTone(ctx, 523.25, 0.2, v, 'sine', 0);
    playTone(ctx, 659.25, 0.2, v, 'sine', 0.12);
    playTone(ctx, 783.99, 0.22, v, 'sine', 0.24);
    playTone(ctx, 1046.5, 0.42, v, 'sine', 0.36);
  }
}

export function fireFeedback(type: AlertCueType, settings: AppSettings): void {
  const shouldPlayAudio =
    type === 'tap' || type === 'decrement'
      ? settings.soundEnabled && settings.tapSoundEnabled
      : settings.soundEnabled;

  if (shouldPlayAudio) {
    playCueSound(type, settings.soundProfile, settings.volume);
  }

  const patterns: Record<AlertCueType, number | number[]> = {
    tap: 18,
    decrement: 12,
    interval: [80, 50, 80],
    work: [120, 60, 120],
    rest: [180],
    target: [60, 40, 60, 40, 140],
    complete: [200, 90, 200, 90, 320],
  };

  triggerHaptic(patterns[type], settings.hapticsEnabled, type);
}

export async function requestNotificationPermission(): Promise<NotificationPermission | 'unsupported'> {
  if (typeof window === 'undefined' || !('Notification' in window)) {
    return 'unsupported';
  }
  if (Notification.permission === 'granted') return 'granted';
  try {
    return await Notification.requestPermission();
  } catch {
    return Notification.permission;
  }
}

export function sendBrowserNotification(title: string, body: string, enabled: boolean): void {
  if (!enabled) return;
  if (typeof window === 'undefined' || !('Notification' in window)) return;
  if (Notification.permission !== 'granted') return;
  try {
    new Notification(title, {
      body,
      tag: 'tally-plus-timer',
    });
  } catch {
    // Ignore if blocked in iframe/mobile browser
  }
}
