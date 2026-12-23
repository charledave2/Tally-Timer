import { useEffect, useState } from 'react';
import type { RefObject } from 'react';

interface OnboardingTourProps {
  step: 1 | 2;
  targetRef: RefObject<HTMLElement | null>;
  onNext: () => void;
  onFinish: () => void;
}

interface MeasureState {
  top: number;
  left: number;
  width: number;
  height: number;
  vw: number;
}

export function OnboardingTour({
  step,
  targetRef,
  onNext,
  onFinish,
}: OnboardingTourProps) {
  const [measure, setMeasure] = useState<MeasureState>({
    top: 16,
    left: 16,
    width: 176,
    height: 36,
    vw: typeof window !== 'undefined' ? window.innerWidth : 390,
  });

  useEffect(() => {
    const update = () => {
      const el = targetRef.current;
      const vw = window.innerWidth;
      if (!el) {
        setMeasure((prev) => ({ ...prev, vw }));
        return;
      }
      const r = el.getBoundingClientRect();
      setMeasure({
        top: r.top,
        left: r.left,
        width: r.width,
        height: r.height,
        vw,
      });
    };

    update();
    window.addEventListener('resize', update);
    window.addEventListener('orientationchange', update);
    window.addEventListener('scroll', update, { passive: true });
    return () => {
      window.removeEventListener('resize', update);
      window.removeEventListener('orientationchange', update);
      window.removeEventListener('scroll', update);
    };
  }, [targetRef, step]);

  const cardWidth = Math.min(320, measure.vw - 32);
  const cardLeft = Math.max(16, Math.min(measure.left, measure.vw - cardWidth - 16));
  const cardTop = measure.top + measure.height + 16;

  // Point arrow accurately toward Timer (step 1) or Tally (step 2) relative to clamped cardLeft
  const anchorX =
    step === 1
      ? measure.left + measure.width * 0.78
      : measure.left + measure.width * 0.22;
  const arrowLeft = Math.max(20, Math.min(cardWidth - 34, anchorX - cardLeft - 7));

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="onboarding-title"
      className="fixed inset-0 z-50"
    >
      {/* Dimmed backdrop */}
      <div
        className="fixed inset-0 bg-black/55 backdrop-blur-[1.5px] transition-opacity"
        onClick={onFinish}
      />

      {/* Floating Coach-Mark Card */}
      <div
        className="fixed transition-all duration-200"
        style={{
          top: cardTop,
          left: cardLeft,
          width: cardWidth,
        }}
      >
        <div
          aria-hidden="true"
          className="w-3.5 h-3.5 rotate-45 bg-surface border-l border-t border-hairline absolute -top-[7px]"
          style={{ left: arrowLeft }}
        />

        <div className="relative bg-surface border border-hairline rounded-2xl p-4 shadow-2xl flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold text-accent tabular-nums">
              {step} / 2
            </span>
            <button
              type="button"
              onClick={onFinish}
              className="text-xs font-medium text-ink-muted hover:text-ink cursor-pointer"
            >
              Skip
            </button>
          </div>

          <div className="space-y-1">
            <h2 id="onboarding-title" className="text-sm font-bold text-ink">
              {step === 1 ? 'Switch to Timer' : 'Back to Tally'}
            </h2>
            <p className="text-xs text-ink-muted leading-relaxed">
              {step === 1
                ? 'Tap Timer in the header above to open Countdown and Stopwatch.'
                : 'Tap Tally anytime to go back. Your timer keeps running in the background.'}
            </p>
          </div>

          <div className="flex items-center justify-end gap-2 pt-1">
            {step === 1 ? (
              <button
                type="button"
                onClick={onNext}
                className="tap-press h-9 px-4 rounded-full bg-accent hover:bg-accent-hover text-white text-xs font-semibold cursor-pointer"
              >
                Try Timer
              </button>
            ) : (
              <button
                type="button"
                onClick={onFinish}
                className="tap-press h-9 px-4 rounded-full bg-accent hover:bg-accent-hover text-white text-xs font-semibold cursor-pointer"
              >
                Got it
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
