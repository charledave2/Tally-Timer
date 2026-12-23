import { useEffect, useState } from 'react';

interface SplashScreenProps {
  onDone: () => void;
}

const MAJOR_TICKS = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330];

export function SplashScreen({ onDone }: SplashScreenProps) {
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    const leaveTimer = window.setTimeout(() => {
      setLeaving(true);
    }, 900);

    const doneTimer = window.setTimeout(() => {
      onDone();
    }, 1200);

    return () => {
      window.clearTimeout(leaveTimer);
      window.clearTimeout(doneTimer);
    };
  }, [onDone]);

  return (
    <div
      aria-hidden="true"
      className={`fixed inset-0 z-[100] bg-canvas flex flex-col items-center justify-center gap-6 select-none transition-all duration-300 ease-out ${
        leaving ? 'opacity-0 scale-[1.03] pointer-events-none' : 'opacity-100 scale-100'
      }`}
    >
      <div className="relative w-24 h-24 sm:w-28 sm:h-28">
        <svg viewBox="0 0 100 100" className="w-full h-full overflow-visible">
          {/* Subtle track ring */}
          <circle
            cx="50"
            cy="50"
            r="40"
            fill="none"
            className="stroke-surface-subtle"
            strokeWidth="5"
          />

          {/* Tick marks fading in around dial */}
          <g className="animate-splash-ticks">
            {MAJOR_TICKS.map((deg) => (
              <line
                key={deg}
                x1="50"
                y1="16"
                x2="50"
                y2={deg % 90 === 0 ? '22.5' : '20'}
                transform={`rotate(${deg} 50 50)`}
                className="stroke-accent/65"
                strokeWidth={deg % 90 === 0 ? '2.4' : '1.5'}
                strokeLinecap="round"
              />
            ))}
          </g>

          {/* Animated stopwatch sweep ring */}
          <circle
            cx="50"
            cy="50"
            r="40"
            fill="none"
            className="stroke-accent animate-splash-ring"
            strokeWidth="5.2"
            strokeLinecap="round"
          />

          {/* Bold center "+" popping in */}
          <g className="animate-splash-plus">
            <rect x="46.2" y="34" width="7.6" height="32" rx="3.8" className="fill-ink" />
            <rect x="34" y="46.2" width="32" height="7.6" rx="3.8" className="fill-ink" />
          </g>
        </svg>
      </div>

      {/* Wordmark */}
      <div className="animate-splash-word flex items-center text-[22px] sm:text-2xl tracking-tight leading-none font-bold text-ink">
        <span>Tally</span>
        <span className="mx-1.5 text-accent">+</span>
        <span className="font-medium text-ink-muted">Timer</span>
      </div>
    </div>
  );
}
