import { useState } from 'react';
import { Flag, Minus, Plus, RotateCcw, Save, Timer, X } from 'lucide-react';
import type { TallyCategory, TallySavePayload, TallyState } from '../types/app';
import { formatClock } from '../utils/time';

interface TallyPageProps {
  tally: TallyState;
  elapsedMs: number;
  focusMode: boolean;
  onIncrement: () => void;
  onDecrement: () => void;
  onReset: () => void;
  onSave: (payload: TallySavePayload) => void;
  onStepChange: (step: number) => void;
  onGoalChange: (goal: number | null) => void;
}

const STEP_OPTIONS = [1, 5, 10] as const;
const CATEGORY_OPTIONS: TallyCategory[] = [
  'Event',
  'Inventory',
  'Workout',
  'Habit',
  'Other',
];

export function TallyPage({
  tally,
  elapsedMs,
  focusMode,
  onIncrement,
  onDecrement,
  onReset,
  onSave,
  onStepChange,
  onGoalChange,
}: TallyPageProps) {
  const [goalModalOpen, setGoalModalOpen] = useState(false);
  const [goalDraft, setGoalDraft] = useState<string>('');
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const [saveTitle, setSaveTitle] = useState('');
  const [saveCategory, setSaveCategory] = useState<TallyCategory>('Event');
  const [saveNote, setSaveNote] = useState('');

  const openSaveModal = () => {
    setSaveTitle('');
    setSaveNote('');
    setSaveModalOpen(true);
  };

  const handleConfirmSave = (e: React.FormEvent) => {
    e.preventDefault();
    onSave({
      title: saveTitle.trim() || `${saveCategory} Tally`,
      category: saveCategory,
      note: saveNote.trim(),
    });
    setSaveModalOpen(false);
  };

  const hasGoal = tally.goal !== null && tally.goal > 0;
  const goalReached = hasGoal && tally.count >= (tally.goal as number);
  const progressPct = hasGoal
    ? Math.min(100, Math.round((tally.count / (tally.goal as number)) * 100))
    : 0;

  const openGoalEditor = () => {
    setGoalDraft(tally.goal !== null ? String(tally.goal) : '');
    setGoalModalOpen(true);
  };

  const handleSaveGoal = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = goalDraft.trim();
    if (!trimmed) {
      onGoalChange(null);
      setGoalModalOpen(false);
      return;
    }
    const parsed = Number.parseInt(trimmed, 10);
    onGoalChange(!Number.isNaN(parsed) && parsed > 0 ? parsed : null);
    setGoalModalOpen(false);
  };

  const countDigits = String(tally.count).length;
  const countSizeClass =
    countDigits >= 6
      ? 'text-[52px] sm:text-[74px] landscape:text-[56px] lg:landscape:text-[76px]'
      : countDigits >= 4
      ? 'text-[68px] sm:text-[96px] landscape:text-[68px] lg:landscape:text-[96px]'
      : 'text-[clamp(4.75rem,24vw,8.25rem)] landscape:text-[clamp(3.75rem,11vh,6.75rem)]';

  return (
    <div className="flex-1 flex flex-col justify-between min-h-0">
      {/* Sub-header row: independent elapsed time readout (left) + Set goal chip (right) */}
      {!focusMode ? (
        <div className="flex items-center justify-between gap-2 sm:gap-3 pt-0.5 sm:pt-1 shrink-0">
          <div
            aria-label="Elapsed time"
            className="tpt-float min-h-[36px] sm:min-h-[38px] px-3 sm:px-3.5 rounded-full flex items-center gap-1.5 sm:gap-2 text-xs font-medium text-ink-muted whitespace-nowrap tabular-nums select-none"
          >
            <Timer
              className={`w-3.5 h-3.5 ${tally.startedAt !== null ? 'text-accent' : 'text-ink-muted'}`}
            />
            <span className={tally.startedAt !== null ? 'text-ink font-semibold' : ''}>
              {formatClock(elapsedMs)}
            </span>
          </div>

          <button
            type="button"
            onClick={openGoalEditor}
            className="tap-press tpt-float min-h-[36px] sm:min-h-[38px] px-3 sm:px-3.5 rounded-full flex items-center gap-1.5 sm:gap-2 text-xs font-medium text-ink-muted hover:text-ink cursor-pointer whitespace-nowrap tabular-nums"
          >
            <Flag
              className={`w-3.5 h-3.5 ${goalReached ? 'text-accent fill-current' : 'text-ink-muted'}`}
            />
            <span className={hasGoal ? 'text-ink' : ''}>
              {hasGoal ? `${tally.count} / ${tally.goal}` : 'Set goal'}
            </span>
          </button>
        </div>
      ) : (
        <div className="h-[24px] sm:h-[38px] shrink-0" aria-hidden="true" />
      )}

      {/* Adaptive body: vertical stack in portrait, balanced 2-column in landscape */}
      <div className="flex-1 flex flex-col justify-between landscape:grid landscape:grid-cols-12 landscape:items-center landscape:gap-8 min-h-0">
        {/* Focal numeral + goal progress + step selector pill */}
        <div className="flex-1 flex flex-col items-center justify-center py-4 sm:py-10 landscape:py-2 landscape:col-span-6 select-none min-w-0">
          <div
            aria-live="polite"
            className={`font-bold tabular-nums text-ink leading-none tracking-tight ${countSizeClass}`}
          >
            {tally.count}
          </div>

          {hasGoal && (
            <div className="mt-3 sm:mt-4 w-40 sm:w-48 flex flex-col items-center gap-1.5">
              <div className="w-full h-1.5 rounded-full bg-surface-subtle overflow-hidden">
                <div
                  className="h-full rounded-full bg-accent transition-all duration-150"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <span
                className={`text-xs tabular-nums ${
                  goalReached ? 'text-accent font-medium' : 'text-ink-muted'
                }`}
              >
                {goalReached ? 'Goal reached' : `${progressPct}% of ${tally.goal}`}
              </span>
            </div>
          )}

          {/* Step selector floating pill (+1 | +5 | +10) */}
          {!focusMode && (
            <div
              role="group"
              aria-label="Increment step size"
              className="tpt-float mt-6 sm:mt-10 landscape:mt-5 p-1.5 rounded-full inline-flex items-center gap-1"
            >
              {STEP_OPTIONS.map((step) => {
                const active = tally.step === step;
                return (
                  <button
                    key={step}
                    type="button"
                    onClick={() => onStepChange(step)}
                    className={`tap-press h-10 sm:h-11 min-w-[46px] sm:min-w-[48px] px-3 rounded-full text-sm font-medium tabular-nums cursor-pointer transition-colors ${
                      active
                        ? 'bg-accent text-white shadow-sm'
                        : 'text-ink hover:bg-surface-subtle'
                    }`}
                  >
                    +{step}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Action Dock: bottom in portrait, right column in landscape */}
        <div className="pb-1 sm:pb-4 landscape:pb-0 landscape:col-span-6 flex flex-col gap-2.5 sm:gap-3 w-full">
          {!focusMode && (
            <div className="grid grid-cols-2 gap-2.5 sm:gap-3">
              <button
                type="button"
                onClick={onReset}
                disabled={tally.count === 0}
                className="tap-press tpt-float h-[48px] sm:h-[52px] rounded-2xl flex items-center justify-center gap-2 text-sm font-medium text-ink disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
              >
                <RotateCcw className="w-[17px] h-[17px] text-ink-muted" />
                <span>Reset</span>
              </button>

              <button
                type="button"
                onClick={openSaveModal}
                disabled={tally.count === 0}
                className="tap-press tpt-float h-[48px] sm:h-[52px] rounded-2xl flex items-center justify-center gap-2 text-sm font-medium text-ink disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
              >
                <Save className="w-[17px] h-[17px] text-accent" />
                <span>Save</span>
              </button>
            </div>
          )}

          <div className="grid grid-cols-[88px_1fr] min-[380px]:grid-cols-[106px_1fr] sm:grid-cols-[124px_1fr] gap-2.5 sm:gap-3">
            <button
              type="button"
              onClick={onDecrement}
              disabled={tally.count <= 0}
              aria-label={`Decrease count by ${tally.step}`}
              className="tap-press tpt-float h-[76px] sm:h-[92px] landscape:h-[96px] rounded-[24px] sm:rounded-[26px] flex items-center justify-center text-ink disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
            >
              <Minus className="w-7 h-7 stroke-[2.2]" />
            </button>

            <button
              type="button"
              onClick={onIncrement}
              aria-label={`Increase count by ${tally.step}`}
              className="tap-press tpt-accent-btn h-[76px] sm:h-[92px] landscape:h-[96px] rounded-[24px] sm:rounded-[26px] flex items-center justify-center cursor-pointer"
            >
              <Plus className="w-9 h-9 stroke-[2.4]" />
            </button>
          </div>
        </div>
      </div>

      {/* Goal Editor Modal */}
      {goalModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="goal-modal-title"
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-xs p-0 sm:p-4"
        >
          <form
            onSubmit={handleSaveGoal}
            className="w-full sm:max-w-sm max-h-[90dvh] overflow-y-auto bg-surface rounded-t-3xl sm:rounded-3xl p-5 sm:p-6 shadow-2xl border border-hairline flex flex-col gap-4"
          >
            <div className="sm:hidden w-10 h-1 rounded-full bg-surface-subtle mx-auto -mt-2 mb-1" />

            <div className="flex items-center justify-between">
              <h2 id="goal-modal-title" className="text-base font-semibold text-ink">
                Set target goal
              </h2>
              <button
                type="button"
                onClick={() => setGoalModalOpen(false)}
                aria-label="Close"
                className="w-9 h-9 rounded-full flex items-center justify-center text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <input
              type="number"
              min={1}
              max={999999}
              placeholder="e.g., 50"
              autoFocus
              value={goalDraft}
              onChange={(e) => setGoalDraft(e.target.value)}
              className="w-full h-14 px-4 rounded-2xl bg-surface-subtle text-ink text-center font-mono text-2xl font-bold tabular-nums focus:outline-none focus:ring-2 focus:ring-accent"
            />

            <div className="flex flex-wrap gap-2 justify-center">
              {[20, 50, 100, 500].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setGoalDraft(String(preset))}
                  className="h-9 px-3.5 rounded-full bg-surface-subtle text-ink text-xs font-medium tabular-nums cursor-pointer hover:opacity-80"
                >
                  {preset}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 gap-2.5 pt-1">
              <button
                type="button"
                onClick={() => {
                  onGoalChange(null);
                  setGoalModalOpen(false);
                }}
                className="h-12 rounded-2xl bg-surface-subtle text-ink text-sm font-medium cursor-pointer"
              >
                Clear
              </button>
              <button
                type="submit"
                className="h-12 rounded-2xl bg-accent hover:bg-accent-hover text-white text-sm font-semibold cursor-pointer"
              >
                Save goal
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Save Tally Record Modal */}
      {saveModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="save-tally-title"
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-xs p-0 sm:p-4"
        >
          <form
            onSubmit={handleConfirmSave}
            className="w-full sm:max-w-sm max-h-[90dvh] overflow-y-auto bg-surface rounded-t-3xl sm:rounded-3xl p-5 sm:p-6 shadow-2xl border border-hairline flex flex-col gap-3.5 sm:gap-4"
          >
            <div className="sm:hidden w-10 h-1 rounded-full bg-surface-subtle mx-auto -mt-2 mb-1" />

            <div className="flex items-center justify-between">
              <h2 id="save-tally-title" className="text-base font-semibold text-ink">
                Save tally
              </h2>
              <button
                type="button"
                onClick={() => setSaveModalOpen(false)}
                aria-label="Close"
                className="w-9 h-9 rounded-full flex items-center justify-center text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Summary readout */}
            <div className="rounded-2xl bg-surface-subtle px-4 py-3 flex items-center justify-between tabular-nums">
              <div>
                <div className="text-[11px] text-ink-muted">Count</div>
                <div className="font-mono text-2xl font-bold text-ink leading-tight">
                  {tally.count}
                  {hasGoal && (
                    <span className="text-sm font-normal text-ink-muted">
                      {' '}
                      / {tally.goal}
                    </span>
                  )}
                </div>
              </div>
              <div className="text-right">
                <div className="text-[11px] text-ink-muted">Elapsed</div>
                <div className="font-mono text-base font-semibold text-ink">
                  {formatClock(elapsedMs)}
                </div>
              </div>
            </div>

            {/* Name */}
            <label className="flex flex-col gap-1.5 text-xs text-ink-muted">
              <span>Name</span>
              <input
                type="text"
                maxLength={50}
                autoFocus
                placeholder="e.g., Sunday Event Entrance"
                value={saveTitle}
                onChange={(e) => setSaveTitle(e.target.value)}
                className="h-11 px-3.5 rounded-2xl bg-surface-subtle text-ink text-sm placeholder:text-ink-muted/70 focus:outline-none focus:ring-2 focus:ring-accent"
              />
            </label>

            {/* Type / Category */}
            <div className="flex flex-col gap-1.5 text-xs text-ink-muted">
              <span>Type</span>
              <div className="flex flex-wrap gap-1.5">
                {CATEGORY_OPTIONS.map((category) => {
                  const active = saveCategory === category;
                  return (
                    <button
                      key={category}
                      type="button"
                      onClick={() => setSaveCategory(category)}
                      className={`h-9 px-3.5 rounded-full text-xs font-medium cursor-pointer transition-colors ${
                        active
                          ? 'bg-accent text-white shadow-xs'
                          : 'bg-surface-subtle text-ink-muted hover:text-ink'
                      }`}
                    >
                      {category}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Note */}
            <label className="flex flex-col gap-1.5 text-xs text-ink-muted">
              <span>Note (optional)</span>
              <textarea
                rows={3}
                maxLength={240}
                placeholder="Add details, location, or remarks..."
                value={saveNote}
                onChange={(e) => setSaveNote(e.target.value)}
                className="p-3 rounded-2xl bg-surface-subtle text-ink text-sm placeholder:text-ink-muted/70 focus:outline-none focus:ring-2 focus:ring-accent resize-none"
              />
            </label>

            <div className="grid grid-cols-2 gap-2.5 pt-1">
              <button
                type="button"
                onClick={() => setSaveModalOpen(false)}
                className="h-12 rounded-2xl bg-surface-subtle text-ink text-sm font-medium cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="h-12 rounded-2xl bg-accent hover:bg-accent-hover text-white text-sm font-semibold cursor-pointer"
              >
                Save record
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
