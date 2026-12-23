import { useState } from 'react';
import {
  AlertCircle,
  Calendar,
  Dumbbell,
  Flag,
  Hash,
  Hourglass,
  Package,
  Repeat,
  Search,
  Tag,
  Timer,
  Trash2,
  X,
} from 'lucide-react';
import type { AppTab, SavedRecord, TallyCategory } from '../types/app';
import { formatClock, formatDateShort } from '../utils/time';
import { usePWAInstall } from '../hooks/usePWAInstall';
import { PWAInstallButton } from './PWAInstallButton';

interface HistorySheetProps {
  scope: AppTab;
  records: SavedRecord[];
  onClose: () => void;
  onDelete: (id: string) => void;
  onClearScope: () => void;
}

const TIMER_FILTERS = ['countdown', 'stopwatch'] as const;

function getCategoryIcon(category?: TallyCategory) {
  switch (category) {
    case 'Event':
      return Calendar;
    case 'Inventory':
      return Package;
    case 'Workout':
      return Dumbbell;
    case 'Habit':
      return Repeat;
    default:
      return Tag;
  }
}

export function HistorySheet({
  scope,
  records,
  onClose,
  onDelete,
  onClearScope,
}: HistorySheetProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [timerFilter, setTimerFilter] = useState<'countdown' | 'stopwatch'>('countdown');
  const { isInstallable, isInstalled, isIOS } = usePWAInstall();

  const isTally = scope === 'tally';

  const scopedRecords = records.filter((rec) =>
    isTally
      ? rec.kind === 'tally'
      : rec.kind === 'countdown' || rec.kind === 'stopwatch'
  );

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filtered = scopedRecords.filter((rec) => {
    if (isTally) {
      if (!normalizedQuery) return true;
      return (
        (rec.title || '').toLowerCase().includes(normalizedQuery) ||
        (rec.note || '').toLowerCase().includes(normalizedQuery) ||
        (rec.category || '').toLowerCase().includes(normalizedQuery)
      );
    }
    return rec.kind === timerFilter;
  });

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="history-sheet-title"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-xs p-0 sm:p-4"
    >
      <div className="w-full sm:max-w-md max-h-[88dvh] bg-surface rounded-t-3xl sm:rounded-3xl border border-hairline shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 pt-5 pb-4 flex flex-col gap-3.5 border-b border-hairline">
          <div className="sm:hidden w-10 h-1 rounded-full bg-surface-subtle mx-auto -mt-2" />

          <div className="flex items-center justify-between gap-3">
            <h2 id="history-sheet-title" className="text-base font-bold tracking-tight text-ink">
              {isTally ? 'Tally history' : 'Timer history'}
            </h2>
            <div className="flex items-center gap-1">
              {scopedRecords.length > 0 && (
                <button
                  type="button"
                  onClick={onClearScope}
                  className="h-9 px-3 rounded-full text-xs font-medium text-ink-muted hover:text-red-600 dark:hover:text-red-400 hover:bg-surface-subtle cursor-pointer transition-colors"
                >
                  Clear all
                </button>
              )}
              <button
                type="button"
                onClick={onClose}
                aria-label="Close history"
                className="w-9 h-9 rounded-full flex items-center justify-center text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {isTally ? (
            <div className="relative flex items-center">
              <Search className="w-4 h-4 text-ink-muted absolute left-3.5 pointer-events-none" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search name, type, or note"
                aria-label="Search tally history"
                className="w-full h-10 pl-9.5 pr-9 rounded-full bg-surface-subtle text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-accent"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery('')}
                  aria-label="Clear search"
                  className="w-7 h-7 rounded-full flex items-center justify-center text-ink-muted hover:text-ink absolute right-1.5 cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-1 p-1 rounded-full bg-surface-subtle">
              {TIMER_FILTERS.map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setTimerFilter(tab)}
                  className={`h-9 rounded-full text-xs font-semibold capitalize cursor-pointer transition-colors ${
                    timerFilter === tab
                      ? 'bg-surface text-ink shadow-xs'
                      : 'text-ink-muted hover:text-ink'
                  }`}
                >
                  {tab}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Scrollable Card List */}
        <div className="flex-1 overflow-y-auto p-4 space-y-2.5 bg-canvas/55">
          {filtered.length === 0 ? (
            <div className="py-14 flex flex-col items-center justify-center text-center gap-2">
              <div className="w-11 h-11 rounded-2xl bg-surface-subtle flex items-center justify-center text-ink-muted">
                {isTally ? (
                  <Hash className="w-5 h-5" />
                ) : timerFilter === 'countdown' ? (
                  <Hourglass className="w-5 h-5" />
                ) : (
                  <Timer className="w-5 h-5" />
                )}
              </div>
              <p className="text-sm font-medium text-ink-muted">
                {scopedRecords.length === 0
                  ? isTally
                    ? 'No tally records'
                    : 'No timer records'
                  : isTally
                  ? 'No matching records'
                  : `No ${timerFilter} records`}
              </p>
            </div>
          ) : (
            filtered.map((rec) => {
              const CategoryIcon = getCategoryIcon(rec.category);
              const isStopwatchRec = rec.kind === 'stopwatch';

              return (
                <article
                  key={rec.id}
                  className="bg-surface border border-hairline rounded-2xl p-4 flex flex-col gap-2.5"
                >
                  {isTally ? (
                    <>
                      {/* Top row: Icon + Title/Meta + Delete */}
                      <div className="flex items-start gap-3">
                        <div className="w-9 h-9 rounded-xl bg-accent-soft text-accent flex items-center justify-center shrink-0 mt-0.5">
                          <CategoryIcon className="w-[18px] h-[18px]" aria-hidden="true" />
                        </div>

                        <div className="min-w-0 flex-1">
                          <h3 className="text-[15px] font-semibold text-ink leading-snug truncate">
                            {rec.title || `${rec.category || 'Tally'} record`}
                          </h3>
                          <div className="mt-0.5 flex items-center gap-1.5 text-xs text-ink-muted leading-none">
                            <span>{rec.category || 'Other'}</span>
                            <span aria-hidden="true">·</span>
                            <span className="tabular-nums">
                              {formatDateShort(rec.timestamp)}
                            </span>
                          </div>
                        </div>

                        <button
                          type="button"
                          onClick={() => onDelete(rec.id)}
                          aria-label="Delete saved record"
                          className="w-8 h-8 -mt-1 -mr-1 rounded-full flex items-center justify-center text-ink-muted hover:text-red-600 dark:hover:text-red-400 hover:bg-surface-subtle cursor-pointer shrink-0 transition-colors"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>

                      {/* Note block (aligned to title column) */}
                      {rec.note && (
                        <p className="pl-12 text-xs text-ink-muted leading-relaxed break-words">
                          {rec.note}
                        </p>
                      )}

                      {/* Metrics footer row */}
                      <div className="pt-2.5 border-t border-hairline flex items-center justify-between gap-4 tabular-nums">
                        <div className="inline-flex items-center gap-1.5 text-ink">
                          <Hash className="w-3.5 h-3.5 text-accent shrink-0" aria-hidden="true" />
                          <span className="font-mono text-base font-bold leading-none">
                            {rec.count ?? 0}
                          </span>
                          {rec.goal ? (
                            <span className="font-mono text-xs text-ink-muted leading-none">
                              / {rec.goal}
                            </span>
                          ) : null}
                        </div>

                        {typeof rec.durationMs === 'number' && rec.durationMs > 0 && (
                          <div
                            title="Elapsed time"
                            aria-label={`Elapsed time ${formatClock(rec.durationMs)}`}
                            className="inline-flex items-center gap-1.5 text-ink-muted"
                          >
                            <Timer className="w-3.5 h-3.5 text-ink-muted shrink-0" aria-hidden="true" />
                            <span className="font-mono text-xs font-medium leading-none">
                              {formatClock(rec.durationMs)}
                            </span>
                          </div>
                        )}
                      </div>
                    </>
                  ) : (
                    (() => {
                      const hasOvertime =
                        !isStopwatchRec &&
                        typeof rec.overtimeMs === 'number' &&
                        rec.overtimeMs > 0;
                      return (
                        <div className="flex items-center gap-3">
                          <div
                            className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                              hasOvertime
                                ? 'bg-red-500/12 text-red-600 dark:text-red-400'
                                : 'bg-accent-soft text-accent'
                            }`}
                          >
                            {isStopwatchRec ? (
                              <Timer className="w-5 h-5" aria-hidden="true" />
                            ) : (
                              <Hourglass className="w-5 h-5" aria-hidden="true" />
                            )}
                          </div>

                          <div className="min-w-0 flex-1">
                            <div className="flex items-baseline flex-wrap gap-x-2 gap-y-0.5">
                              <span
                                className={`font-mono text-xl font-bold tabular-nums leading-tight ${
                                  hasOvertime
                                    ? 'text-red-600 dark:text-red-400'
                                    : 'text-ink'
                                }`}
                              >
                                {formatClock(rec.durationMs ?? 0, {
                                  showMs: isStopwatchRec,
                                })}
                              </span>
                              {hasOvertime && (
                                <span className="inline-flex items-center gap-1 text-xs font-mono font-semibold tabular-nums text-red-600 dark:text-red-400">
                                  <AlertCircle
                                    className="w-3 h-3 shrink-0"
                                    aria-hidden="true"
                                  />
                                  <span>
                                    +{formatClock(rec.overtimeMs ?? 0)} OT
                                  </span>
                                </span>
                              )}
                            </div>
                            <div className="mt-1 flex items-center flex-wrap gap-x-2 gap-y-0.5 text-xs text-ink-muted leading-none tabular-nums">
                              {hasOvertime &&
                                typeof rec.targetDurationMs === 'number' && (
                                  <>
                                    <span>
                                      Set {formatClock(rec.targetDurationMs)}
                                    </span>
                                    <span aria-hidden="true">·</span>
                                  </>
                                )}
                              <span>{formatDateShort(rec.timestamp)}</span>
                              {isStopwatchRec && (rec.lapCount ?? 0) > 0 && (
                                <>
                                  <span aria-hidden="true">·</span>
                                  <span className="inline-flex items-center gap-1">
                                    <Flag
                                      className="w-3 h-3 text-accent shrink-0"
                                      aria-hidden="true"
                                    />
                                    <span>
                                      {rec.lapCount}{' '}
                                      {rec.lapCount === 1 ? 'lap' : 'laps'}
                                    </span>
                                  </span>
                                </>
                              )}
                            </div>
                          </div>

                          <button
                            type="button"
                            onClick={() => onDelete(rec.id)}
                            aria-label="Delete saved record"
                            className="w-9 h-9 rounded-full flex items-center justify-center text-ink-muted hover:text-red-600 dark:hover:text-red-400 hover:bg-surface-subtle cursor-pointer shrink-0 transition-colors"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      );
                    })()
                  )}
                </article>
              );
            })
          )}
        </div>

        {!isInstalled && (isInstallable || isIOS) && (
          <div className="px-4 py-3 border-t border-hairline bg-surface shrink-0">
            <PWAInstallButton variant="inline" />
          </div>
        )}
      </div>
    </div>
  );
}
