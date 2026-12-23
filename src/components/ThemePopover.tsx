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
      className="fixed inset-0 z-50 flex items-start justify-center sm:justify-end [@media(max-height:520px)]:items-center [@media(max-height:520px)]:justify-center bg-black/25 backdrop-blur-[1px] px-safe pt-[max(4rem,env(safe-area-inset-top,0px))] sm:pt-[max(5rem,env(safe-area-inset-top,0px))] pb-[max(1rem,env(safe-area-inset-bottom,0px))] [@media(max-height:520px)]:pt-[max(0.75rem,env(safe-area-inset-top,0px))] [@media(max-height:520px)]:pb-[max(0.75rem,env(safe-area-inset-bottom,0px))]"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[336px] [@media(max-height:520px)]:max-w-[600px] max-h-[calc(100dvh-1.5rem)] overflow-y-auto bg-surface border border-hairline rounded-3xl p-4 sm:p-5 [@media(max-height:520px)]:p-3.5 shadow-2xl space-y-4 [@media(max-height:520px)]:space-y-3 sm:mr-2 md:mr-[max(1rem,calc((100vw-680px)/2))] lg:mr-[max(1rem,calc((100vw-780px)/2))] [@media(max-height:520px)]:mr-0"
      >
        <div className="flex items-center justify-between gap-3">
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
            className={`tap-press h-10 [@media(max-height:520px)]:h-9 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer transition-colors ${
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
            className={`tap-press h-10 [@media(max-height:520px)]:h-9 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer transition-colors ${
              isDark
                ? 'bg-surface text-ink shadow-xs'
                : 'text-ink-muted hover:text-ink'
            }`}
          >
            <Moon className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Dark</span>
          </button>
        </div>

        {/* Mini-app UI Preview Palette Grid */}
        <div className="pt-3 [@media(max-height:520px)]:pt-2.5 border-t border-hairline space-y-2.5 [@media(max-height:520px)]:space-y-2">
          <div className="text-[11px] font-medium text-ink-muted uppercase tracking-wider">
            Color palette
          </div>
          <div className="grid grid-cols-3 [@media(max-height:520px)]:grid-cols-6 gap-2.5 [@media(max-height:520px)]:gap-2">
            {COLOR_PALETTES.map((option) => {
              const active = option.id === palette;
              const accent = isDark ? option.darkAccent : option.lightAccent;
              const canvas = isDark ? option.darkCanvas : option.lightCanvas;
              const surface = isDark ? option.darkSurface : option.lightSurface;
              const subtle = isDark ? option.darkSubtle : option.lightSubtle;
              const lineMuted = isDark
                ? 'rgba(255,255,255,0.22)'
                : 'rgba(15,23,42,0.16)';

              return (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => onChangePalette(option.id)}
                  aria-pressed={active}
                  className={`tap-press relative rounded-2xl p-2 [@media(max-height:520px)]:p-1.5 flex flex-col items-center gap-2 [@media(max-height:520px)]:gap-1.5 border transition-all cursor-pointer ${
                    active
                      ? 'bg-accent-soft/80 border-accent/60 text-ink shadow-xs'
                      : 'bg-surface-subtle/50 border-hairline text-ink-muted hover:text-ink hover:bg-surface-subtle'
                  }`}
                >
                  {/* Floating active check badge */}
                  {active && (
                    <span
                      className="absolute -top-1.5 -right-1.5 w-5 h-5 rounded-full flex items-center justify-center text-white shadow-sm ring-2 ring-surface"
                      style={{ backgroundColor: accent }}
                    >
                      <Check className="w-3 h-3" strokeWidth={3} aria-hidden="true" />
                    </span>
                  )}

                  {/* Miniature Tally + Timer interface preview */}
                  <div
                    className="w-full h-[52px] [@media(max-height:520px)]:h-[40px] rounded-xl p-1.5 [@media(max-height:520px)]:p-1 flex flex-col justify-between border border-black/8 dark:border-white/10 shadow-inner"
                    style={{ backgroundColor: canvas }}
                    aria-hidden="true"
                  >
                    {/* Mini top bar */}
                    <div className="flex items-center justify-between px-0.5">
                      <span
                        className="h-1.5 [@media(max-height:520px)]:h-1 w-6 [@media(max-height:520px)]:w-5 rounded-full"
                        style={{ backgroundColor: lineMuted }}
                      />
                      <span
                        className="w-2 h-2 [@media(max-height:520px)]:w-1.5 [@media(max-height:520px)]:h-1.5 rounded-full"
                        style={{ backgroundColor: subtle }}
                      />
                    </div>

                    {/* Mini progress / numeral accent */}
                    <div className="px-0.5 space-y-1">
                      <div
                        className="h-1 w-full rounded-full overflow-hidden"
                        style={{ backgroundColor: subtle }}
                      >
                        <div
                          className="h-full w-2/3 rounded-full"
                          style={{ backgroundColor: accent }}
                        />
                      </div>
                    </div>

                    {/* Mini bottom action row: subtle "-" + bold accent "+" */}
                    <div className="grid grid-cols-[1fr_2fr] gap-1">
                      <span
                        className="h-3.5 [@media(max-height:520px)]:h-2.5 rounded-[5px] [@media(max-height:520px)]:rounded-[4px] border border-black/5 dark:border-white/5"
                        style={{ backgroundColor: surface }}
                      />
                      <span
                        className="h-3.5 [@media(max-height:520px)]:h-2.5 rounded-[5px] [@media(max-height:520px)]:rounded-[4px] flex items-center justify-center"
                        style={{ backgroundColor: accent }}
                      >
                        <span className="w-1.5 h-[1.5px] rounded-full bg-white/95" />
                      </span>
                    </div>
                  </div>

                  <span className="text-[11px] [@media(max-height:520px)]:text-[10px] font-semibold leading-none tracking-tight">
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
