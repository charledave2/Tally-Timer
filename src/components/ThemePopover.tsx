import { useEffect } from 'react';
import { Check, Moon, Sun, X } from 'lucide-react';
import type { ColorPaletteId } from '../types/app';
import { COLOR_PALETTES } from '../constants/palettes';

interface ThemePopoverProps {
  isDark: boolean;
  palette: ColorPaletteId;
  onChangeTheme: (mode: 'light' | 'dark') => void;
  onChangePalette: (palette: ColorPaletteId) => void;
  onClose: () => void;
}

export function ThemePopover({
  isDark,
  palette,
  onChangeTheme,
  onChangePalette,
  onClose,
}: ThemePopoverProps) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Theme and color palette"
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-start justify-center sm:justify-end bg-black/25 backdrop-blur-[1px] pt-16 sm:pt-20 px-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[320px] bg-surface border border-hairline rounded-3xl p-4 shadow-2xl space-y-4 sm:mr-2 md:mr-[max(1rem,calc((100vw-680px)/2))] lg:mr-[max(1rem,calc((100vw-780px)/2))]"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-ink">Theme & colors</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close theme menu"
            className="w-8 h-8 -mr-1 rounded-full flex items-center justify-center text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Light / Dark switcher */}
        <div className="grid grid-cols-2 gap-1 p-1 rounded-2xl bg-surface-subtle">
          <button
            type="button"
            onClick={() => onChangeTheme('light')}
            className={`tap-press h-10 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer transition-colors ${
              !isDark
                ? 'bg-surface text-ink shadow-xs'
                : 'text-ink-muted hover:text-ink'
            }`}
          >
            <Sun className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Light</span>
          </button>

          <button
            type="button"
            onClick={() => onChangeTheme('dark')}
            className={`tap-press h-10 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer transition-colors ${
              isDark
                ? 'bg-surface text-ink shadow-xs'
                : 'text-ink-muted hover:text-ink'
            }`}
          >
            <Moon className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Dark</span>
          </button>
        </div>

        {/* Color palette grid */}
        <div className="pt-3 border-t border-hairline space-y-2.5">
          <div className="text-[11px] font-medium text-ink-muted uppercase tracking-wider">
            Color palette
          </div>
          <div className="grid grid-cols-3 gap-2">
            {COLOR_PALETTES.map((option) => {
              const active = option.id === palette;
              const swatchAccent = isDark ? option.darkAccent : option.lightAccent;
              const swatchCanvas = isDark ? option.darkCanvas : option.lightCanvas;
              return (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => onChangePalette(option.id)}
                  aria-pressed={active}
                  className={`tap-press rounded-2xl py-2.5 px-2 flex flex-col items-center gap-1.5 border cursor-pointer transition-all ${
                    active
                      ? 'bg-accent-soft border-accent/50 text-ink'
                      : 'bg-surface-subtle/60 border-transparent text-ink-muted hover:text-ink hover:bg-surface-subtle'
                  }`}
                >
                  <span
                    className="relative w-8 h-8 rounded-full flex items-center justify-center border border-black/10 dark:border-white/15 shadow-xs"
                    style={{
                      background: `linear-gradient(135deg, ${swatchAccent} 60%, ${swatchCanvas} 60%)`,
                    }}
                  >
                    {active && (
                      <Check
                        className="w-3.5 h-3.5 text-white drop-shadow-xs -translate-x-[3px] -translate-y-[3px]"
                        strokeWidth={3}
                        aria-hidden="true"
                      />
                    )}
                  </span>
                  <span className="text-[11px] font-semibold leading-none">
                    {option.label}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
