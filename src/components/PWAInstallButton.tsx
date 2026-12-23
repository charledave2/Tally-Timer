import { useState } from 'react';
import { Download, Share, X } from 'lucide-react';
import { usePWAInstall } from '../hooks/usePWAInstall';

interface PWAInstallButtonProps {
  variant?: 'inline' | 'banner';
  onDismiss?: () => void;
}

export function PWAInstallButton({ variant = 'inline', onDismiss }: PWAInstallButtonProps) {
  const { isInstallable, isInstalled, isIOS, install } = usePWAInstall();
  const [showIOSGuide, setShowIOSGuide] = useState(false);

  if (isInstalled) {
    return null;
  }

  if (!isInstallable && !isIOS) {
    return null;
  }

  const handleClick = () => {
    if (isInstallable) {
      void install();
    } else if (isIOS) {
      setShowIOSGuide(true);
    }
  };

  return (
    <>
      {variant === 'banner' ? (
        <div className="flex items-center justify-between gap-2.5 px-3.5 py-2.5 rounded-2xl tpt-float shadow-lg">
          <div className="flex items-center gap-2.5 min-w-0">
            <img
              src="/pwa-192x192.png"
              alt=""
              width={28}
              height={28}
              className="w-7 h-7 rounded-lg shrink-0"
            />
            <span className="text-xs font-semibold text-ink truncate">
              Install Tally + Timer
            </span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={handleClick}
              className="tap-press tpt-accent-btn h-8 px-3 rounded-xl text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Install</span>
            </button>
            {onDismiss && (
              <button
                type="button"
                onClick={onDismiss}
                aria-label="Dismiss install prompt"
                className="w-8 h-8 rounded-xl flex items-center justify-center text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      ) : (
        <button
          type="button"
          onClick={handleClick}
          className="tap-press w-full h-10 px-4 rounded-xl bg-accent-soft text-accent hover:opacity-90 text-xs font-semibold flex items-center justify-center gap-2 cursor-pointer transition-opacity"
        >
          {isIOS ? (
            <Share className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
          ) : (
            <Download className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
          )}
          <span>{isIOS ? 'Add to Home Screen' : 'Install app'}</span>
        </button>
      )}

      {showIOSGuide && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="ios-install-title"
          className="fixed inset-0 z-[70] flex items-center justify-center bg-black/45 backdrop-blur-xs p-4"
        >
          <div className="w-full max-w-xs bg-surface border border-hairline rounded-3xl p-5 shadow-2xl space-y-4">
            <div className="flex items-start justify-between gap-2">
              <h3 id="ios-install-title" className="text-sm font-bold text-ink">
                Install on iPhone / iPad
              </h3>
              <button
                type="button"
                onClick={() => setShowIOSGuide(false)}
                aria-label="Close guide"
                className="w-8 h-8 -mt-1 -mr-1 rounded-full flex items-center justify-center text-ink-muted hover:text-ink hover:bg-surface-subtle cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <ol className="text-xs text-ink-muted space-y-2 leading-relaxed list-decimal list-inside">
              <li>
                Tap the <strong className="text-ink">Share</strong> button in Safari.
              </li>
              <li>
                Scroll and tap <strong className="text-ink">Add to Home Screen</strong>.
              </li>
              <li>
                Tap <strong className="text-ink">Add</strong> to launch it like an app.
              </li>
            </ol>
            <button
              type="button"
              onClick={() => setShowIOSGuide(false)}
              className="tap-press tpt-accent-btn w-full h-10 rounded-xl text-xs font-semibold cursor-pointer"
            >
              Got it
            </button>
          </div>
        </div>
      )}
    </>
  );
}
