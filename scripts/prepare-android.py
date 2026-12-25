"""Patch Capacitor-generated Android project with volume keys, adaptive status bar, native haptics, floating timer overlay, background alarm service, splash, and icons."""

from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ANDROID_MAIN = ROOT / "android" / "app" / "src" / "main"
ANDROID_RES = ANDROID_MAIN / "res"
PACKAGE_DIR = ANDROID_MAIN / "java" / "com" / "tallyplustimer" / "app"
MAIN_JAVA_CANDIDATES = list((ANDROID_MAIN / "java").rglob("MainActivity.java"))

MAIN_ACTIVITY_CONTENT = """package com.tallyplustimer.app;

import android.Manifest;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.provider.Settings;
import android.view.KeyEvent;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.BridgeActivity;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {
    private static final int LIGHT_BG = Color.parseColor("#F8F9FB");
    private static final int DARK_BG = Color.parseColor("#0D1016");
    private static final int REQ_POST_NOTIFICATIONS = 4102;

    private static MainActivity activeInstance;

    private volatile boolean tallyVolumeActive = true;
    private volatile boolean currentIsDark = false;
    private volatile int currentBgColor = LIGHT_BG;
    private volatile boolean awaitingOverlayPermission = false;
    private volatile String pendingOverlayJson = null;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        activeInstance = this;
        applySystemBars(currentIsDark, currentBgColor);
        if (getBridge() != null && getBridge().getWebView() != null) {
            WebView webView = getBridge().getWebView();
            webView.addJavascriptInterface(new TPTBridge(), "TPTNative");
        }
        handleIncomingIntent(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIncomingIntent(intent);
        pushLiveNativeState("resume");
    }

    @Override
    public void onResume() {
        super.onResume();
        activeInstance = this;
        if (awaitingOverlayPermission) {
            awaitingOverlayPermission = false;
            boolean granted = hasOverlayPermission();
            emitJsEvent(
                "tpt:overlay-permission-changed",
                "{\\\"granted\\\":" + granted + "}"
            );
            if (granted && pendingOverlayJson != null) {
                String stateJson = pendingOverlayJson;
                pendingOverlayJson = null;
                startOverlayService(stateJson, FloatingTimerService.ACTION_START);
            } else {
                pendingOverlayJson = null;
            }
        }
        pushLiveNativeState("resume");
    }

    @Override
    public void onDestroy() {
        if (activeInstance == this) {
            activeInstance = null;
        }
        super.onDestroy();
    }

    private void pushLiveNativeState(String eventName) {
        String nativeState = FloatingTimerService.buildStateJsonWithEvent(eventName);
        if (nativeState != null && !nativeState.isEmpty()) {
            emitJsEvent("tpt:native-timer-action", nativeState);
        }
    }

    private void handleIncomingIntent(Intent intent) {
        if (intent == null) return;
        if ("timer".equals(intent.getStringExtra("openTab"))) {
            intent.removeExtra("openTab");
            emitJsEvent("tpt:open-timer-tab", "{}");
            pushLiveNativeState("open_app");
        }
    }

    public static void notifyJsFromService(String jsonDetail) {
        MainActivity inst = activeInstance;
        if (inst != null && jsonDetail != null) {
            inst.emitJsEvent("tpt:native-timer-action", jsonDetail);
        }
    }

    private void emitJsEvent(String eventName, String jsonDetail) {
        if (getBridge() == null || getBridge().getWebView() == null) return;
        final WebView webView = getBridge().getWebView();
        final String safeDetail = (jsonDetail == null || jsonDetail.isEmpty()) ? "{}" : jsonDetail;
        webView.post(() -> {
            String js = "window.dispatchEvent(new CustomEvent('" + eventName + "',{detail:" + safeDetail + "}));";
            webView.evaluateJavascript(js, null);
        });
    }

    private boolean hasOverlayPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            return Settings.canDrawOverlays(this);
        }
        return true;
    }

    private void openOverlayPermissionSettings() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            try {
                Intent intent = new Intent(
                    Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    Uri.parse("package:" + getPackageName())
                );
                startActivity(intent);
            } catch (Exception ignored) {
                try {
                    startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION));
                } catch (Exception ignored2) {
                    // Ignore if OS blocks intent
                }
            }
        }
    }

    private void ensureNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED) {
                ActivityCompat.requestPermissions(
                    this,
                    new String[]{Manifest.permission.POST_NOTIFICATIONS},
                    REQ_POST_NOTIFICATIONS
                );
            }
        }
    }

    private void startOverlayService(String jsonState, String action) {
        Intent intent = new Intent(this, FloatingTimerService.class);
        intent.setAction(action);
        if (jsonState != null) {
            intent.putExtra(FloatingTimerService.EXTRA_STATE_JSON, jsonState);
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            ContextCompat.startForegroundService(this, intent);
        } else {
            startService(intent);
        }
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            applySystemBars(currentIsDark, currentBgColor);
        }
    }

    @SuppressWarnings("deprecation")
    private void applySystemBars(boolean isDark, int bgColor) {
        Window window = getWindow();
        if (window == null) return;

        WindowCompat.setDecorFitsSystemWindows(window, true);
        window.clearFlags(
            WindowManager.LayoutParams.FLAG_TRANSLUCENT_STATUS
                | WindowManager.LayoutParams.FLAG_TRANSLUCENT_NAVIGATION
        );
        window.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
        window.setStatusBarColor(bgColor);
        window.setNavigationBarColor(bgColor);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            window.setNavigationBarContrastEnforced(false);
        }
        if (window.getDecorView() != null) {
            window.getDecorView().setBackgroundColor(bgColor);
        }

        WindowInsetsControllerCompat controller =
            WindowCompat.getInsetsController(window, window.getDecorView());
        if (controller != null) {
            controller.setAppearanceLightStatusBars(!isDark);
            controller.setAppearanceLightNavigationBars(!isDark);
        }
    }

    @SuppressWarnings("deprecation")
    private Vibrator getDeviceVibrator() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            VibratorManager vm = (VibratorManager) getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
            return vm != null ? vm.getDefaultVibrator() : null;
        }
        return (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
    }

    @SuppressWarnings("deprecation")
    private void triggerNativeHaptic(String kind) {
        Vibrator vibrator = getDeviceVibrator();
        if (vibrator == null || !vibrator.hasVibrator()) return;

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            boolean hasAmp = vibrator.hasAmplitudeControl();
            VibrationEffect effect;
            if ("decrement".equals(kind)) {
                effect = VibrationEffect.createOneShot(16, hasAmp ? 180 : VibrationEffect.DEFAULT_AMPLITUDE);
            } else if ("interval".equals(kind) || "work".equals(kind)) {
                effect = VibrationEffect.createWaveform(new long[]{0, 75, 50, 75}, -1);
            } else if ("rest".equals(kind)) {
                effect = VibrationEffect.createOneShot(160, VibrationEffect.DEFAULT_AMPLITUDE);
            } else if ("target".equals(kind)) {
                effect = VibrationEffect.createWaveform(new long[]{0, 55, 40, 55, 40, 120}, -1);
            } else if ("complete".equals(kind)) {
                effect = VibrationEffect.createWaveform(new long[]{0, 180, 90, 180, 90, 280}, -1);
            } else {
                effect = VibrationEffect.createOneShot(24, hasAmp ? 230 : VibrationEffect.DEFAULT_AMPLITUDE);
            }
            vibrator.vibrate(effect);
        } else {
            long duration = "decrement".equals(kind) ? 16L : 24L;
            vibrator.vibrate(duration);
        }
    }

    public class TPTBridge {
        @JavascriptInterface
        public void setVolumeMode(boolean enabled) {
            tallyVolumeActive = enabled;
        }

        @JavascriptInterface
        public void setTheme(boolean isDark, String hexColor) {
            currentIsDark = isDark;
            int parsed = isDark ? DARK_BG : LIGHT_BG;
            if (hexColor != null && !hexColor.isEmpty()) {
                try {
                    parsed = Color.parseColor(hexColor);
                } catch (IllegalArgumentException ignored) {
                    parsed = isDark ? DARK_BG : LIGHT_BG;
                }
            }
            currentBgColor = parsed;
            final int targetColor = parsed;
            runOnUiThread(() -> applySystemBars(isDark, targetColor));
        }

        @JavascriptInterface
        public void haptic(String kind) {
            runOnUiThread(() -> triggerNativeHaptic(kind != null ? kind : "tap"));
        }

        @JavascriptInterface
        public boolean canDrawOverlays() {
            return hasOverlayPermission();
        }

        @JavascriptInterface
        public void openOverlaySettings() {
            runOnUiThread(() -> {
                awaitingOverlayPermission = true;
                openOverlayPermissionSettings();
            });
        }

        @JavascriptInterface
        public void requestNotificationPermission() {
            runOnUiThread(() -> ensureNotificationPermission());
        }

        @JavascriptInterface
        public boolean startFloatingTimer(String jsonState) {
            if (!hasOverlayPermission()) {
                runOnUiThread(() -> {
                    pendingOverlayJson = jsonState;
                    awaitingOverlayPermission = true;
                    openOverlayPermissionSettings();
                });
                return false;
            }
            runOnUiThread(() -> {
                ensureNotificationPermission();
                startOverlayService(jsonState, FloatingTimerService.ACTION_START);
            });
            return true;
        }

        @JavascriptInterface
        public void syncFloatingTimer(String jsonState) {
            String safeJson = jsonState != null ? jsonState : "{}";
            if (!FloatingTimerService.isServiceRunning()) {
                try {
                    JSONObject obj = new JSONObject(safeJson);
                    String syncKind = obj.optString("syncKind", "state");
                    if ("state".equals(syncKind) && obj.optBoolean("running", false)) {
                        runOnUiThread(() -> {
                            ensureNotificationPermission();
                            startOverlayService(safeJson, FloatingTimerService.ACTION_SYNC);
                        });
                    }
                } catch (Exception ignored) {
                }
                return;
            }
            runOnUiThread(() -> startOverlayService(safeJson, FloatingTimerService.ACTION_SYNC));
        }

        @JavascriptInterface
        public void stopFloatingTimer() {
            if (!FloatingTimerService.isServiceRunning()) return;
            runOnUiThread(() -> {
                Intent intent = new Intent(MainActivity.this, FloatingTimerService.class);
                intent.setAction(FloatingTimerService.ACTION_HIDE_OVERLAY);
                startService(intent);
            });
        }

        @JavascriptInterface
        public void dismissTimerAlarm() {
            if (!FloatingTimerService.isServiceRunning()) return;
            runOnUiThread(() -> {
                Intent intent = new Intent(MainActivity.this, FloatingTimerService.class);
                intent.setAction(FloatingTimerService.ACTION_DISMISS_ALARM);
                startService(intent);
            });
        }

        @JavascriptInterface
        public boolean isOverlayActive() {
            return FloatingTimerService.isOverlayShowing();
        }

        @JavascriptInterface
        public String getNativeTimerState() {
            String state = FloatingTimerService.buildStateJson();
            return state != null ? state : "";
        }

        @JavascriptInterface
        public String drainPendingTimerHistory() {
            return FloatingTimerService.drainPendingHistory(MainActivity.this);
        }
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        if (tallyVolumeActive) {
            int keyCode = event.getKeyCode();
            if (keyCode == KeyEvent.KEYCODE_VOLUME_UP || keyCode == KeyEvent.KEYCODE_VOLUME_DOWN) {
                if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) {
                    final String dir = keyCode == KeyEvent.KEYCODE_VOLUME_UP ? "up" : "down";
                    if (getBridge() != null && getBridge().getWebView() != null) {
                        final WebView webView = getBridge().getWebView();
                        webView.post(() ->
                            webView.evaluateJavascript(
                                "window.dispatchEvent(new CustomEvent('tpt:volume-tally',{detail:{direction:'" + dir + "'}}));",
                                null
                            )
                        );
                    }
                }
                return true;
            }
        }
        return super.dispatchKeyEvent(event);
    }
}
"""

FLOATING_SERVICE_CONTENT = """package com.tallyplustimer.app;

import android.animation.ArgbEvaluator;
import android.animation.ObjectAnimator;
import android.animation.ValueAnimator;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.media.RingtoneManager;
import android.media.ToneGenerator;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;
import android.os.VibrationAttributes;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.core.app.NotificationCompat;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

public class FloatingTimerService extends Service {
    public static final String ACTION_START = "com.tallyplustimer.app.action.FLOATING_START";
    public static final String ACTION_SYNC = "com.tallyplustimer.app.action.FLOATING_SYNC";
    public static final String ACTION_TOGGLE_PAUSE = "com.tallyplustimer.app.action.TOGGLE_PAUSE";
    public static final String ACTION_DISMISS_ALARM = "com.tallyplustimer.app.action.DISMISS_ALARM";
    public static final String ACTION_HIDE_OVERLAY = "com.tallyplustimer.app.action.HIDE_OVERLAY";
    public static final String ACTION_STOP = "com.tallyplustimer.app.action.STOP";
    public static final String EXTRA_STATE_JSON = "state_json";

    private static final String PREFS_NAME = "tpt_native_timer_prefs";
    private static final String KEY_PENDING_HISTORY = "pending_history_v1";
    private static final String CHANNEL_ONGOING_ID = "tpt_timer_ongoing_v1";
    private static final String CHANNEL_ALARM_ID = "tpt_timer_alarm_v1";
    private static final int NOTIF_ONGOING_ID = 1001;
    private static final int NOTIF_ALARM_ID = 1002;
    private static final int DEFAULT_ACCENT = Color.parseColor("#FF5A1F");
    private static final int ALERT_RED = Color.parseColor("#DC2626");
    private static final int ALERT_RED_SOFT = Color.parseColor("#FCA5A5");

    private static final Object STATE_LOCK = new Object();
    private static final Object HISTORY_LOCK = new Object();
    private static volatile boolean serviceRunning = false;
    private static volatile boolean overlayShowing = false;
    private static volatile String sMode = "countdown";
    private static volatile boolean sRunning = false;
    private static volatile long sTargetDurationMs = 180_000L;
    private static volatile long sAccumulatedMs = 0L;
    private static volatile long sAnchorElapsedRealtime = 0L;
    private static volatile boolean sAlarmTriggered = false;
    private static volatile boolean sAlarmDismissed = false;
    private static volatile boolean sHasStartedOnce = false;
    private static volatile String sSessionId = "";
    private static volatile int sAccentColor = DEFAULT_ACCENT;
    private static volatile boolean sIsDark = false;
    private static volatile boolean sSoundEnabled = true;
    private static volatile boolean sHapticsEnabled = true;

    private WindowManager windowManager;
    private WindowManager.LayoutParams overlayParams;
    private FrameLayout rootFrame;

    // Collapsed pill views
    private LinearLayout pillContainer;
    private GradientDrawable pillBgDrawable;
    private View pillDotView;
    private ObjectAnimator pillDotPulse;
    private TextView pillTimeText;
    private TextView pillDismissBtn;
    private ImageView pillPlayPauseBtn;

    // Expanded card views
    private LinearLayout cardContainer;
    private GradientDrawable cardBgDrawable;
    private LinearLayout cardHeaderRow;
    private View cardDotView;
    private ObjectAnimator cardDotPulse;
    private TextView cardModeLabel;
    private TextView cardTimeText;
    private ImageView cardCollapseBtn;
    private ImageView cardCloseBtn;
    private TextView cardDismissBtn;
    private LinearLayout cardPlayPauseBtn;
    private ImageView cardPlayPauseIcon;
    private TextView cardPlayPauseLabel;
    private LinearLayout cardResetBtn;
    private ImageView cardResetIcon;
    private TextView cardResetLabel;
    private TextView cardAddMinBtn;
    private LinearLayout cardAlertCueBtn;
    private ImageView cardAlertCueIcon;
    private TextView cardAlertCueLabel;
    private LinearLayout cardOpenAppBtn;
    private ImageView cardOpenAppIcon;
    private TextView cardOpenAppLabel;

    // Blinking visual alert animator
    private ValueAnimator alertBlinkAnimator;
    private boolean blinkActive = false;

    private Handler handler;
    private Runnable tickRunnable;
    private Runnable alarmToneRunnable;
    private MediaPlayer alarmPlayer;
    private ToneGenerator toneGenerator;
    private PowerManager.WakeLock wakeLock;
    private NotificationManager notificationManager;

    private boolean wantOverlay = false;
    private boolean isExpanded = false;
    private String lastRenderedKey = "";
    private long lastNotifUpdateMs = 0L;

    public static boolean isServiceRunning() {
        return serviceRunning;
    }

    public static boolean isOverlayShowing() {
        return overlayShowing;
    }

    public static String buildStateJson() {
        return buildStateJsonWithEvent(null);
    }

    public static String buildStateJsonWithEvent(String eventName) {
        synchronized (STATE_LOCK) {
            if (!sHasStartedOnce) return null;
            try {
                JSONObject obj = new JSONObject();
                obj.put("mode", sMode);
                obj.put("running", sRunning);
                obj.put("targetDurationMs", sTargetDurationMs);
                obj.put("accumulatedMs", getCurrentElapsedMsLocked());
                obj.put("overlayVisible", overlayShowing);
                obj.put("alarmTriggered", sAlarmTriggered);
                obj.put("alarmDismissed", sAlarmDismissed);
                obj.put("soundEnabled", sSoundEnabled);
                obj.put("hapticsEnabled", sHapticsEnabled);
                obj.put("sessionId", sSessionId != null ? sSessionId : "");
                obj.put("serviceRunning", serviceRunning);
                obj.put("updatedAt", System.currentTimeMillis());
                if (eventName != null && !eventName.isEmpty()) {
                    obj.put("event", eventName);
                }
                return obj.toString();
            } catch (Exception e) {
                return null;
            }
        }
    }

    private static String ensureSessionIdLocked(long nowMs) {
        if (sSessionId == null || sSessionId.isEmpty()) {
            sSessionId = "tsess-" + nowMs;
        }
        return sSessionId;
    }

    public static void enqueuePendingHistory(Context context, JSONObject entry) {
        if (context == null || entry == null) return;
        synchronized (HISTORY_LOCK) {
            try {
                SharedPreferences prefs = context.getApplicationContext()
                    .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
                String raw = prefs.getString(KEY_PENDING_HISTORY, "[]");
                JSONArray arr = new JSONArray(raw);
                String entryId = entry.optString("id", "");
                JSONArray next = new JSONArray();
                boolean replaced = false;
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject item = arr.optJSONObject(i);
                    if (item == null) continue;
                    if (!entryId.isEmpty() && entryId.equals(item.optString("id", ""))) {
                        next.put(entry);
                        replaced = true;
                    } else {
                        next.put(item);
                    }
                }
                if (!replaced) {
                    next.put(entry);
                }
                prefs.edit().putString(KEY_PENDING_HISTORY, next.toString()).apply();
            } catch (Exception ignored) {
            }
        }
    }

    public static String drainPendingHistory(Context context) {
        if (context == null) return "[]";
        synchronized (HISTORY_LOCK) {
            try {
                SharedPreferences prefs = context.getApplicationContext()
                    .getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
                String raw = prefs.getString(KEY_PENDING_HISTORY, "[]");
                prefs.edit().putString(KEY_PENDING_HISTORY, "[]").apply();
                return raw != null && !raw.isEmpty() ? raw : "[]";
            } catch (Exception ignored) {
                return "[]";
            }
        }
    }

    private static long getCurrentElapsedMsLocked() {
        if (sRunning && sAnchorElapsedRealtime > 0L) {
            return Math.max(0L, sAccumulatedMs + (SystemClock.elapsedRealtime() - sAnchorElapsedRealtime));
        }
        return Math.max(0L, sAccumulatedMs);
    }

    @Override
    public void onCreate() {
        super.onCreate();
        serviceRunning = true;
        windowManager = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
        notificationManager = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        handler = new Handler(Looper.getMainLooper());
        createNotificationChannels();

        tickRunnable = new Runnable() {
            @Override
            public void run() {
                onTick();
                handler.postDelayed(this, 180L);
            }
        };
    }

    private void runOnMain(Runnable task) {
        if (Looper.myLooper() == Looper.getMainLooper()) {
            task.run();
        } else if (handler != null) {
            handler.post(task);
        }
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        if (overlayShowing && rootFrame != null) {
            rootFrame.post(this::clampOverlayToScreen);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : null;
        String json = intent != null ? intent.getStringExtra(EXTRA_STATE_JSON) : null;

        if (ACTION_STOP.equals(action)) {
            stopAlarm();
            stopAlertBlink();
            cancelAlarmNotification();
            removeOverlay();
            releaseWakeLock();
            synchronized (STATE_LOCK) {
                sRunning = false;
                sAlarmTriggered = false;
                sAlarmDismissed = false;
                sHasStartedOnce = false;
            }
            stopForegroundCompat();
            stopSelf();
            return START_NOT_STICKY;
        }

        if (ACTION_DISMISS_ALARM.equals(action)) {
            dismissAlarmInternal();
            broadcastStateToApp("dismiss");
            return START_STICKY;
        }

        if (ACTION_HIDE_OVERLAY.equals(action)) {
            hideOverlayKeepingTimer();
            boolean shouldStop;
            synchronized (STATE_LOCK) {
                shouldStop = !sRunning && !sAlarmTriggered;
            }
            if (shouldStop) {
                stopForegroundCompat();
                stopSelf();
                return START_NOT_STICKY;
            }
            updateOngoingNotification(true);
            return START_STICKY;
        }

        if (ACTION_TOGGLE_PAUSE.equals(action)) {
            togglePauseInternal();
            broadcastStateToApp("toggle_pause");
            return START_STICKY;
        }

        if (json != null && !json.isEmpty()) {
            applyIncomingJson(json, ACTION_START.equals(action));
        }

        if (ACTION_START.equals(action)) {
            wantOverlay = true;
            isExpanded = false;
            startForegroundCompat(buildOngoingNotification());
            runOnMain(() -> {
                if (canDrawOverlay()) {
                    ensureOverlayView();
                    applyExpandedState();
                    lastRenderedKey = "";
                    renderOverlay();
                }
            });
        } else if (ACTION_SYNC.equals(action)) {
            startForegroundCompat(buildOngoingNotification());
            boolean keepAlive;
            synchronized (STATE_LOCK) {
                keepAlive = sRunning || wantOverlay || overlayShowing || isAlarmActiveLocked();
            }
            if (!keepAlive) {
                stopAlarm();
                stopAlertBlink();
                releaseWakeLock();
                stopForegroundCompat();
                stopSelf();
                return START_NOT_STICKY;
            }
            runOnMain(() -> {
                if (wantOverlay && canDrawOverlay()) {
                    ensureOverlayView();
                }
                if (overlayShowing) {
                    lastRenderedKey = "";
                    renderOverlay();
                }
            });
        } else {
            startForegroundCompat(buildOngoingNotification());
        }

        syncWakeLock();
        handler.removeCallbacks(tickRunnable);
        handler.post(tickRunnable);
        updateOngoingNotification(true);
        return START_STICKY;
    }

    private void applyIncomingJson(String json, boolean isExplicitStart) {
        try {
            JSONObject obj = new JSONObject(json);
            String syncKind = obj.optString("syncKind", "state");

            if (obj.has("accentHex")) {
                String accentHex = obj.optString("accentHex", "#FF5A1F");
                try {
                    sAccentColor = Color.parseColor(accentHex);
                } catch (IllegalArgumentException ignored) {
                    sAccentColor = DEFAULT_ACCENT;
                }
            }
            if (obj.has("isDark")) {
                sIsDark = obj.optBoolean("isDark", sIsDark);
            }

            if ("appearance".equals(syncKind)) {
                lastRenderedKey = "";
                return;
            }

            if ("cue".equals(syncKind)) {
                synchronized (STATE_LOCK) {
                    if (obj.has("soundEnabled")) {
                        sSoundEnabled = obj.optBoolean("soundEnabled", sSoundEnabled);
                    }
                    if (obj.has("hapticsEnabled")) {
                        sHapticsEnabled = obj.optBoolean("hapticsEnabled", sHapticsEnabled);
                    }
                }
                applyLiveAlertCueChanges();
                lastRenderedKey = "";
                return;
            }

            boolean shouldStopAlarm = false;
            boolean shouldStopBlink = false;
            synchronized (STATE_LOCK) {
                if (obj.has("soundEnabled")) {
                    sSoundEnabled = obj.optBoolean("soundEnabled", sSoundEnabled);
                }
                if (obj.has("hapticsEnabled")) {
                    sHapticsEnabled = obj.optBoolean("hapticsEnabled", sHapticsEnabled);
                }

                if (!isExplicitStart && obj.optBoolean("passive", false) && sHasStartedOnce) {
                    return;
                }

                String newMode = "stopwatch".equals(obj.optString("mode")) ? "stopwatch" : "countdown";
                boolean newRunning = obj.optBoolean("running", false);
                long newTarget = Math.max(1000L, obj.optLong("targetDurationMs", 180_000L));
                long newAccum = Math.max(0L, obj.optLong("accumulatedMs", 0L));
                long anchorWall = obj.optLong("anchorTimestamp", 0L);

                long effectiveAccum;
                long effectiveAnchor;
                if (newRunning && anchorWall > 0L) {
                    long deltaSinceAnchor = Math.max(0L, System.currentTimeMillis() - anchorWall);
                    effectiveAccum = newAccum + deltaSinceAnchor;
                    effectiveAnchor = SystemClock.elapsedRealtime();
                } else {
                    effectiveAccum = newAccum;
                    effectiveAnchor = 0L;
                }

                boolean wasReset = !newRunning && newAccum == 0L;
                boolean pausedFromApp = sRunning && !newRunning;
                if (wasReset || !newMode.equals(sMode) || (newTarget != sTargetDurationMs && effectiveAccum < newTarget)) {
                    shouldStopAlarm = true;
                    shouldStopBlink = true;
                    sAlarmTriggered = false;
                    sAlarmDismissed = false;
                } else if ("countdown".equals(newMode) && effectiveAccum < newTarget) {
                    shouldStopAlarm = true;
                    shouldStopBlink = true;
                    sAlarmTriggered = false;
                    sAlarmDismissed = false;
                } else if (pausedFromApp || !newRunning) {
                    // Pausing from the main app (including during overtime) must stop sound, vibration, and blinking immediately
                    shouldStopAlarm = true;
                    shouldStopBlink = true;
                    if (sAlarmTriggered) {
                        sAlarmDismissed = true;
                    }
                }

                sMode = newMode;
                sRunning = newRunning;
                sTargetDurationMs = newTarget;
                sAccumulatedMs = effectiveAccum;
                sAnchorElapsedRealtime = effectiveAnchor;
                String incomingSessionId = obj.optString("sessionId", "");
                if (!incomingSessionId.isEmpty()) {
                    sSessionId = incomingSessionId;
                } else if (wasReset) {
                    sSessionId = "";
                } else if (newRunning || effectiveAccum > 0L) {
                    ensureSessionIdLocked(System.currentTimeMillis());
                }
                sHasStartedOnce = true;
            }

            if (shouldStopAlarm) {
                stopAlarm();
                cancelAlarmNotification();
            }
            if (shouldStopBlink) {
                runOnMain(this::stopAlertBlink);
            }
            applyLiveAlertCueChanges();
            lastRenderedKey = "";
        } catch (Exception ignored) {
        }
    }

    private void onTick() {
        boolean shouldTriggerAlarm = false;
        synchronized (STATE_LOCK) {
            long elapsed = getCurrentElapsedMsLocked();
            if ("countdown".equals(sMode) && sRunning && elapsed >= sTargetDurationMs && !sAlarmTriggered) {
                sAlarmTriggered = true;
                sAlarmDismissed = false;
                shouldTriggerAlarm = true;
            }
        }

        if (shouldTriggerAlarm) {
            triggerAlarmAlert();
            sendAlarmNotification();
            broadcastStateToApp("alarm_triggered");
        }

        if (overlayShowing) {
            runOnMain(this::renderOverlay);
        }

        long now = SystemClock.elapsedRealtime();
        if (now - lastNotifUpdateMs >= 950L) {
            updateOngoingNotification(false);
        }
    }

    private boolean isAlarmActiveLocked() {
        return sAlarmTriggered && !sAlarmDismissed;
    }

    private void togglePauseInternal() {
        long nowElapsed = SystemClock.elapsedRealtime();
        boolean nowRunning;
        synchronized (STATE_LOCK) {
            if (sRunning) {
                // Works identically in normal countdown, stopwatch, AND overtime!
                sAccumulatedMs = getCurrentElapsedMsLocked();
                sRunning = false;
                sAnchorElapsedRealtime = 0L;
                if (sAlarmTriggered) {
                    sAlarmDismissed = true;
                }
                nowRunning = false;
            } else {
                // Resumes smoothly from the exact paused timestamp (including overtime!)
                sRunning = true;
                sAnchorElapsedRealtime = nowElapsed;
                ensureSessionIdLocked(System.currentTimeMillis());
                nowRunning = true;
            }
            sHasStartedOnce = true;
        }

        if (!nowRunning) {
            // Immediately stop alert sound, vibration, notification alarm, and blinking
            stopAlarm();
            cancelAlarmNotification();
            runOnMain(this::stopAlertBlink);
        }

        playControlHaptic();
        syncWakeLock();
        runOnMain(() -> {
            lastRenderedKey = "";
            if (overlayShowing) {
                renderOverlay();
            }
        });
        updateOngoingNotification(true);
    }

    private void resetTimerInternal() {
        long nowWall = System.currentTimeMillis();
        JSONObject savedEntry = null;
        synchronized (STATE_LOCK) {
            long finalElapsed = getCurrentElapsedMsLocked();
            String mode = sMode;
            long target = sTargetDurationMs;
            String sessionId = (sSessionId != null && !sSessionId.isEmpty())
                ? sSessionId
                : ("tsess-" + nowWall);

            // Auto-save to Timer History whenever the timer actually ran (elapsed > 0ms)
            if (finalElapsed > 0L) {
                try {
                    savedEntry = new JSONObject();
                    savedEntry.put("id", sessionId);
                    savedEntry.put("kind", mode);
                    savedEntry.put("timestamp", nowWall);
                    savedEntry.put("durationMs", finalElapsed);
                    if ("countdown".equals(mode)) {
                        savedEntry.put("targetDurationMs", target);
                        savedEntry.put("overtimeMs", Math.max(0L, finalElapsed - target));
                    }
                    savedEntry.put("lapCount", 0);
                } catch (Exception ignored) {
                    savedEntry = null;
                }
            }

            sRunning = false;
            sAccumulatedMs = 0L;
            sAnchorElapsedRealtime = 0L;
            sAlarmTriggered = false;
            sAlarmDismissed = false;
            sSessionId = "";
            sHasStartedOnce = true;
        }

        if (savedEntry != null) {
            enqueuePendingHistory(this, savedEntry);
        }

        stopAlarm();
        cancelAlarmNotification();
        runOnMain(this::stopAlertBlink);
        playControlHaptic();
        syncWakeLock();
        runOnMain(() -> {
            lastRenderedKey = "";
            if (overlayShowing) {
                renderOverlay();
            }
        });
        updateOngoingNotification(true);

        String payload = buildStateJsonWithEvent("reset");
        if (payload != null) {
            try {
                if (savedEntry != null) {
                    JSONObject obj = new JSONObject(payload);
                    obj.put("savedSession", savedEntry);
                    payload = obj.toString();
                }
            } catch (Exception ignored) {
            }
            MainActivity.notifyJsFromService(payload);
        }
    }

    private void addOneMinuteInternal() {
        boolean clearedAlarm = false;
        synchronized (STATE_LOCK) {
            if (!"countdown".equals(sMode)) return;
            sTargetDurationMs += 60_000L;
            long elapsed = getCurrentElapsedMsLocked();
            if (elapsed < sTargetDurationMs && (sAlarmTriggered || sAlarmDismissed)) {
                sAlarmTriggered = false;
                sAlarmDismissed = false;
                clearedAlarm = true;
            }
            sHasStartedOnce = true;
        }
        if (clearedAlarm) {
            stopAlarm();
            cancelAlarmNotification();
            runOnMain(this::stopAlertBlink);
        }
        playControlHaptic();
        runOnMain(() -> {
            lastRenderedKey = "";
            if (overlayShowing) {
                renderOverlay();
            }
        });
        updateOngoingNotification(true);
        broadcastStateToApp("add_minute");
    }

    private void cycleAlertCueInternal() {
        synchronized (STATE_LOCK) {
            if (sSoundEnabled && sHapticsEnabled) {
                sSoundEnabled = false;
                sHapticsEnabled = true;
            } else if (!sSoundEnabled && sHapticsEnabled) {
                sSoundEnabled = false;
                sHapticsEnabled = false;
            } else {
                sSoundEnabled = true;
                sHapticsEnabled = true;
            }
            sHasStartedOnce = true;
        }
        applyLiveAlertCueChanges();
        playControlHaptic();
        runOnMain(() -> {
            lastRenderedKey = "";
            if (overlayShowing) {
                renderOverlay();
            }
        });
        broadcastStateToApp("set_alert_cue");
    }

    private void applyLiveAlertCueChanges() {
        if (!sSoundEnabled) {
            stopAlarmSoundOnly();
        }
        if (!sHapticsEnabled) {
            stopAlarmVibrationOnly();
        }
    }

    private void hideOverlayKeepingTimer() {
        wantOverlay = false;
        isExpanded = false;
        runOnMain(this::removeOverlay);
        broadcastStateToApp("overlay_hidden");
    }

    private void dismissAlarmInternal() {
        synchronized (STATE_LOCK) {
            sAlarmDismissed = true;
        }
        stopAlarm();
        cancelAlarmNotification();
        runOnMain(() -> {
            stopAlertBlink();
            lastRenderedKey = "";
            if (overlayShowing) {
                renderOverlay();
            }
        });
        updateOngoingNotification(true);
    }

    private void broadcastStateToApp(String eventName) {
        String payload = buildStateJsonWithEvent(eventName);
        if (payload != null) {
            MainActivity.notifyJsFromService(payload);
        }
    }

    @SuppressWarnings("deprecation")
    private void playControlHaptic() {
        if (!sHapticsEnabled) return;
        try {
            Vibrator vibrator = getDeviceVibrator();
            if (vibrator == null || !vibrator.hasVibrator()) return;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                vibrator.vibrate(VibrationEffect.createOneShot(18, VibrationEffect.DEFAULT_AMPLITUDE));
            } else {
                vibrator.vibrate(18L);
            }
        } catch (Exception ignored) {
        }
    }

    private boolean tryStartMediaPlayer(Uri uri) {
        if (uri == null) return false;
        MediaPlayer mp = null;
        try {
            mp = new MediaPlayer();
            mp.setDataSource(this, uri);
            AudioAttributes attrs = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ALARM)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build();
            mp.setAudioAttributes(attrs);
            mp.setLooping(true);
            mp.prepare();
            mp.start();
            alarmPlayer = mp;
            return true;
        } catch (Exception ignored) {
            if (mp != null) {
                try {
                    mp.release();
                } catch (Exception ignored2) {
                }
            }
            return false;
        }
    }

    private void startFallbackToneAlarm() {
        stopToneAlarmOnly();
        try {
            toneGenerator = new ToneGenerator(AudioManager.STREAM_ALARM, 95);
            alarmToneRunnable = new Runnable() {
                @Override
                public void run() {
                    if (toneGenerator == null || !sSoundEnabled) return;
                    try {
                        toneGenerator.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 320);
                    } catch (Exception ignored) {
                    }
                    handler.postDelayed(this, 850L);
                }
            };
            handler.post(alarmToneRunnable);
        } catch (Exception ignored) {
            stopToneAlarmOnly();
        }
    }

    @SuppressWarnings("deprecation")
    private void triggerAlarmAlert() {
        if (sSoundEnabled) {
            stopAlarmSoundOnly();
            boolean started = tryStartMediaPlayer(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM));
            if (!started) {
                started = tryStartMediaPlayer(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION));
            }
            if (!started) {
                started = tryStartMediaPlayer(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE));
            }
            if (!started) {
                startFallbackToneAlarm();
            }
        }

        if (sHapticsEnabled) {
            try {
                Vibrator vibrator = getDeviceVibrator();
                if (vibrator != null && vibrator.hasVibrator()) {
                    long[] pattern = new long[]{0, 420, 240, 420, 560};
                    if (Build.VERSION.SDK_INT >= 33) {
                        VibrationEffect effect = vibrator.hasAmplitudeControl()
                            ? VibrationEffect.createWaveform(pattern, new int[]{0, 255, 0, 255, 0}, 0)
                            : VibrationEffect.createWaveform(pattern, 0);
                        VibrationAttributes vibAttrs = new VibrationAttributes.Builder()
                            .setUsage(VibrationAttributes.USAGE_ALARM)
                            .build();
                        vibrator.vibrate(effect, vibAttrs);
                    } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                        VibrationEffect effect = vibrator.hasAmplitudeControl()
                            ? VibrationEffect.createWaveform(pattern, new int[]{0, 255, 0, 255, 0}, 0)
                            : VibrationEffect.createWaveform(pattern, 0);
                        AudioAttributes attrs = new AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_ALARM)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                            .build();
                        vibrator.vibrate(effect, attrs);
                    } else {
                        vibrator.vibrate(pattern, 0);
                    }
                }
            } catch (Exception ignored) {
            }
        }
    }

    private void stopToneAlarmOnly() {
        if (alarmToneRunnable != null && handler != null) {
            handler.removeCallbacks(alarmToneRunnable);
            alarmToneRunnable = null;
        }
        if (toneGenerator != null) {
            try {
                toneGenerator.stopTone();
            } catch (Exception ignored) {
            }
            try {
                toneGenerator.release();
            } catch (Exception ignored) {
            }
            toneGenerator = null;
        }
    }

    private void stopAlarmSoundOnly() {
        if (alarmPlayer != null) {
            try {
                if (alarmPlayer.isPlaying()) {
                    alarmPlayer.stop();
                }
            } catch (Exception ignored) {
            }
            try {
                alarmPlayer.release();
            } catch (Exception ignored) {
            }
            alarmPlayer = null;
        }
        stopToneAlarmOnly();
    }

    private void stopAlarmVibrationOnly() {
        try {
            Vibrator vibrator = getDeviceVibrator();
            if (vibrator != null) {
                vibrator.cancel();
            }
        } catch (Exception ignored) {
        }
    }

    private void stopAlarm() {
        stopAlarmSoundOnly();
        stopAlarmVibrationOnly();
    }

    @SuppressWarnings("deprecation")
    private Vibrator getDeviceVibrator() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            VibratorManager vm = (VibratorManager) getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
            return vm != null ? vm.getDefaultVibrator() : null;
        }
        return (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
    }

    private void syncWakeLock() {
        boolean needLock;
        synchronized (STATE_LOCK) {
            needLock = sRunning && "countdown".equals(sMode);
        }
        if (needLock) {
            if (wakeLock == null) {
                PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
                if (pm != null) {
                    wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "TallyPlusTimer::CountdownLock");
                    wakeLock.setReferenceCounted(false);
                }
            }
            if (wakeLock != null && !wakeLock.isHeld()) {
                wakeLock.acquire(4L * 60L * 60L * 1000L);
            }
        } else {
            releaseWakeLock();
        }
    }

    private void releaseWakeLock() {
        if (wakeLock != null && wakeLock.isHeld()) {
            try {
                wakeLock.release();
            } catch (Exception ignored) {
            }
        }
    }

    private boolean canDrawOverlay() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            return Settings.canDrawOverlays(this);
        }
        return true;
    }

    private int dp(float value) {
        return Math.round(TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics()
        ));
    }

    private ObjectAnimator createPulseAnimator(View target) {
        ObjectAnimator anim = ObjectAnimator.ofFloat(target, "alpha", 1f, 0.2f);
        anim.setDuration(550L);
        anim.setRepeatMode(ValueAnimator.REVERSE);
        anim.setRepeatCount(ValueAnimator.INFINITE);
        return anim;
    }

    private void startAlertBlink(final boolean isAlarmActive, final int accent, final boolean dark) {
        stopAlertBlink();
        blinkActive = true;
        final int fromStroke = ALERT_RED;
        final int toStroke = isAlarmActive ? Color.WHITE : (dark ? ALERT_RED_SOFT : accent);
        final int fromFill = isAlarmActive ? accent : (dark ? Color.parseColor("#11151E") : Color.parseColor("#FFFFFF"));
        final int toFill = isAlarmActive ? ALERT_RED : (dark ? Color.parseColor("#2A1215") : Color.parseColor("#FEF2F2"));
        final int strokePx = dp(isAlarmActive ? 2.5f : 2.5f);

        alertBlinkAnimator = ValueAnimator.ofFloat(0f, 1f);
        alertBlinkAnimator.setDuration(520L);
        alertBlinkAnimator.setRepeatMode(ValueAnimator.REVERSE);
        alertBlinkAnimator.setRepeatCount(ValueAnimator.INFINITE);
        final ArgbEvaluator evaluator = new ArgbEvaluator();
        alertBlinkAnimator.addUpdateListener(anim -> {
            float frac = (float) anim.getAnimatedValue();
            int strokeColor = (int) evaluator.evaluate(frac, fromStroke, toStroke);
            int fillColor = (int) evaluator.evaluate(frac, fromFill, toFill);
            if (!isExpanded && pillBgDrawable != null) {
                pillBgDrawable.setStroke(strokePx, strokeColor);
                pillBgDrawable.setColor(fillColor);
                if (pillContainer != null) pillContainer.invalidate();
            } else if (isExpanded && cardBgDrawable != null) {
                cardBgDrawable.setStroke(strokePx, strokeColor);
                if (cardContainer != null) cardContainer.invalidate();
            }
        });
        alertBlinkAnimator.start();
    }

    private void stopAlertBlink() {
        blinkActive = false;
        if (alertBlinkAnimator != null) {
            alertBlinkAnimator.cancel();
            alertBlinkAnimator = null;
        }
    }

    private View.OnTouchListener createDragTouchListener(final Runnable onShortTap) {
        final int touchSlop = ViewConfiguration.get(this).getScaledTouchSlop();
        return new View.OnTouchListener() {
            private int startX;
            private int startY;
            private float touchX;
            private float touchY;
            private boolean dragged;

            @Override
            public boolean onTouch(View v, MotionEvent event) {
                if (rootFrame == null || overlayParams == null) return false;
                switch (event.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        startX = overlayParams.x;
                        startY = overlayParams.y;
                        touchX = event.getRawX();
                        touchY = event.getRawY();
                        dragged = false;
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        float dx = event.getRawX() - touchX;
                        float dy = event.getRawY() - touchY;
                        if (!dragged && (Math.abs(dx) > touchSlop || Math.abs(dy) > touchSlop)) {
                            dragged = true;
                        }
                        if (dragged) {
                            DisplayMetrics dm = getResources().getDisplayMetrics();
                            int maxX = Math.max(0, dm.widthPixels - rootFrame.getWidth());
                            int maxY = Math.max(0, dm.heightPixels - rootFrame.getHeight());
                            overlayParams.x = Math.max(0, Math.min(maxX, startX + Math.round(dx)));
                            overlayParams.y = Math.max(0, Math.min(maxY, startY + Math.round(dy)));
                            try {
                                windowManager.updateViewLayout(rootFrame, overlayParams);
                            } catch (Exception ignored) {
                            }
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        if (!dragged && onShortTap != null) {
                            onShortTap.run();
                        }
                        return true;
                    default:
                        return false;
                }
            }
        };
    }

    private void clampOverlayToScreen() {
        if (rootFrame == null || overlayParams == null || windowManager == null) return;
        DisplayMetrics dm = getResources().getDisplayMetrics();
        int width = rootFrame.getWidth();
        int height = rootFrame.getHeight();
        if (width <= 0 || height <= 0) {
            rootFrame.measure(
                View.MeasureSpec.makeMeasureSpec(dm.widthPixels, View.MeasureSpec.AT_MOST),
                View.MeasureSpec.makeMeasureSpec(dm.heightPixels, View.MeasureSpec.AT_MOST)
            );
            width = rootFrame.getMeasuredWidth();
            height = rootFrame.getMeasuredHeight();
        }
        int pad = dp(8);
        int maxX = Math.max(pad, dm.widthPixels - width - pad);
        int maxY = Math.max(pad, dm.heightPixels - height - pad);
        int clampedX = Math.max(pad, Math.min(maxX, overlayParams.x));
        int clampedY = Math.max(pad, Math.min(maxY, overlayParams.y));
        if (clampedX != overlayParams.x || clampedY != overlayParams.y) {
            overlayParams.x = clampedX;
            overlayParams.y = clampedY;
            try {
                windowManager.updateViewLayout(rootFrame, overlayParams);
            } catch (Exception ignored) {
            }
        }
    }

    private void setExpanded(boolean expanded) {
        if (isExpanded == expanded && rootFrame != null) return;
        isExpanded = expanded;
        lastRenderedKey = "";
        applyExpandedState();
        renderOverlay();
        if (rootFrame != null && windowManager != null && overlayParams != null) {
            try {
                windowManager.updateViewLayout(rootFrame, overlayParams);
            } catch (Exception ignored) {
            }
            rootFrame.post(this::clampOverlayToScreen);
        }
    }

    private void applyExpandedState() {
        if (pillContainer != null) {
            pillContainer.setVisibility(isExpanded ? View.GONE : View.VISIBLE);
        }
        if (cardContainer != null) {
            cardContainer.setVisibility(isExpanded ? View.VISIBLE : View.GONE);
        }
    }

    private void ensureOverlayView() {
        if (rootFrame != null || windowManager == null) return;

        int overlayType = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
            ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
            : WindowManager.LayoutParams.TYPE_PHONE;

        overlayParams = new WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        );
        overlayParams.gravity = Gravity.TOP | Gravity.START;
        overlayParams.x = dp(18);
        overlayParams.y = dp(130);

        rootFrame = new FrameLayout(this);

        buildCollapsedPill();
        buildExpandedCard();

        rootFrame.addView(pillContainer, new FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT,
            FrameLayout.LayoutParams.WRAP_CONTENT
        ));
        rootFrame.addView(cardContainer, new FrameLayout.LayoutParams(
            dp(268),
            FrameLayout.LayoutParams.WRAP_CONTENT
        ));

        applyExpandedState();

        try {
            windowManager.addView(rootFrame, overlayParams);
            overlayShowing = true;
            lastRenderedKey = "";
        } catch (Exception ignored) {
            rootFrame = null;
            overlayShowing = false;
        }
    }

    private void buildCollapsedPill() {
        pillContainer = new LinearLayout(this);
        pillContainer.setOrientation(LinearLayout.HORIZONTAL);
        pillContainer.setGravity(Gravity.CENTER_VERTICAL);
        pillContainer.setPadding(dp(12), dp(7), dp(7), dp(7));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            pillContainer.setElevation(dp(10));
        }

        pillDotView = new View(this);
        LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(dp(8), dp(8));
        dotLp.setMarginEnd(dp(8));
        pillContainer.addView(pillDotView, dotLp);
        pillDotPulse = createPulseAnimator(pillDotView);

        pillTimeText = new TextView(this);
        pillTimeText.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        pillTimeText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        pillTimeText.setSingleLine(true);
        pillTimeText.setFontFeatureSettings("tnum");
        pillTimeText.setPadding(0, dp(2), dp(8), dp(2));
        pillContainer.addView(pillTimeText, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        pillDismissBtn = new TextView(this);
        pillDismissBtn.setText("Dismiss");
        pillDismissBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        pillDismissBtn.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        pillDismissBtn.setPadding(dp(9), dp(4), dp(9), dp(4));
        GradientDrawable dismissBg = new GradientDrawable();
        dismissBg.setCornerRadius(dp(999));
        dismissBg.setColor(Color.WHITE);
        pillDismissBtn.setBackground(dismissBg);
        pillDismissBtn.setVisibility(View.GONE);
        pillDismissBtn.setOnClickListener(v -> {
            dismissAlarmInternal();
            broadcastStateToApp("dismiss");
        });
        LinearLayout.LayoutParams dismissLp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        );
        dismissLp.setMarginEnd(dp(6));
        pillContainer.addView(pillDismissBtn, dismissLp);

        // Compact Play / Pause button directly on collapsed pill (synced with live sRunning state even in overtime)
        pillPlayPauseBtn = new ImageView(this);
        pillPlayPauseBtn.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        pillPlayPauseBtn.setPadding(dp(6), dp(6), dp(6), dp(6));
        pillPlayPauseBtn.setContentDescription("Pause or resume timer");
        pillPlayPauseBtn.setOnClickListener(v -> {
            togglePauseInternal();
            broadcastStateToApp("toggle_pause");
        });
        pillContainer.addView(pillPlayPauseBtn, new LinearLayout.LayoutParams(dp(28), dp(28)));

        // Tap dot/time area on collapsed pill to EXPAND (does NOT immediately open full-screen app!)
        View.OnTouchListener expandDrag = createDragTouchListener(() -> setExpanded(true));
        pillContainer.setOnTouchListener(expandDrag);
        pillTimeText.setOnTouchListener(expandDrag);
    }

    private void buildExpandedCard() {
        cardContainer = new LinearLayout(this);
        cardContainer.setOrientation(LinearLayout.VERTICAL);
        cardContainer.setPadding(dp(14), dp(12), dp(14), dp(12));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            cardContainer.setElevation(dp(16));
        }

        // 1. HEADER ROW: pulsing dot + live time/label + Collapse + Close (X)
        cardHeaderRow = new LinearLayout(this);
        cardHeaderRow.setOrientation(LinearLayout.HORIZONTAL);
        cardHeaderRow.setGravity(Gravity.CENTER_VERTICAL);
        cardContainer.addView(cardHeaderRow, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        LinearLayout headerLeft = new LinearLayout(this);
        headerLeft.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams leftLp = new LinearLayout.LayoutParams(
            0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
        );
        cardHeaderRow.addView(headerLeft, leftLp);

        LinearLayout labelRow = new LinearLayout(this);
        labelRow.setOrientation(LinearLayout.HORIZONTAL);
        labelRow.setGravity(Gravity.CENTER_VERTICAL);
        headerLeft.addView(labelRow, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        cardDotView = new View(this);
        LinearLayout.LayoutParams cDotLp = new LinearLayout.LayoutParams(dp(7), dp(7));
        cDotLp.setMarginEnd(dp(6));
        labelRow.addView(cardDotView, cDotLp);
        cardDotPulse = createPulseAnimator(cardDotView);

        cardModeLabel = new TextView(this);
        cardModeLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        cardModeLabel.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardModeLabel.setSingleLine(true);
        labelRow.addView(cardModeLabel, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        cardTimeText = new TextView(this);
        cardTimeText.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardTimeText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 22);
        cardTimeText.setSingleLine(true);
        cardTimeText.setFontFeatureSettings("tnum");
        cardTimeText.setPadding(0, dp(2), 0, 0);
        headerLeft.addView(cardTimeText, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        cardCollapseBtn = new ImageView(this);
        cardCollapseBtn.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        cardCollapseBtn.setImageResource(R.drawable.ic_float_collapse);
        cardCollapseBtn.setPadding(dp(7), dp(7), dp(7), dp(7));
        cardCollapseBtn.setContentDescription("Collapse to pill");
        cardCollapseBtn.setOnClickListener(v -> setExpanded(false));
        LinearLayout.LayoutParams colLp = new LinearLayout.LayoutParams(dp(32), dp(32));
        colLp.setMarginEnd(dp(6));
        cardHeaderRow.addView(cardCollapseBtn, colLp);

        cardCloseBtn = new ImageView(this);
        cardCloseBtn.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        cardCloseBtn.setImageResource(R.drawable.ic_float_close);
        cardCloseBtn.setPadding(dp(7), dp(7), dp(7), dp(7));
        cardCloseBtn.setContentDescription("Close floating timer");
        cardCloseBtn.setOnClickListener(v -> {
            hideOverlayKeepingTimer();
            boolean shouldStop;
            synchronized (STATE_LOCK) {
                shouldStop = !sRunning && !sAlarmTriggered;
            }
            if (shouldStop) {
                stopForegroundCompat();
                stopSelf();
            }
        });
        cardHeaderRow.addView(cardCloseBtn, new LinearLayout.LayoutParams(dp(32), dp(32)));

        View.OnTouchListener cardDrag = createDragTouchListener(null);
        cardHeaderRow.setOnTouchListener(cardDrag);
        headerLeft.setOnTouchListener(cardDrag);
        cardContainer.setOnTouchListener(cardDrag);

        // Dismiss Alarm banner button (visible when Time's Up!)
        cardDismissBtn = new TextView(this);
        cardDismissBtn.setText("Dismiss Alarm");
        cardDismissBtn.setGravity(Gravity.CENTER);
        cardDismissBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        cardDismissBtn.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardDismissBtn.setPadding(dp(12), dp(9), dp(12), dp(9));
        cardDismissBtn.setVisibility(View.GONE);
        cardDismissBtn.setOnClickListener(v -> {
            dismissAlarmInternal();
            broadcastStateToApp("dismiss");
        });
        LinearLayout.LayoutParams cdLp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        );
        cdLp.topMargin = dp(10);
        cardContainer.addView(cardDismissBtn, cdLp);

        // 2. QUICK CONTROLS ROW: Play/Pause (accent) | Reset | +1m (countdown only)
        LinearLayout controlsRow = new LinearLayout(this);
        controlsRow.setOrientation(LinearLayout.HORIZONTAL);
        controlsRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams ctrlRowLp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        );
        ctrlRowLp.topMargin = dp(12);
        cardContainer.addView(controlsRow, ctrlRowLp);

        cardPlayPauseBtn = new LinearLayout(this);
        cardPlayPauseBtn.setOrientation(LinearLayout.HORIZONTAL);
        cardPlayPauseBtn.setGravity(Gravity.CENTER);
        cardPlayPauseBtn.setPadding(dp(10), dp(10), dp(10), dp(10));
        cardPlayPauseBtn.setOnClickListener(v -> {
            togglePauseInternal();
            broadcastStateToApp("toggle_pause");
        });

        cardPlayPauseIcon = new ImageView(this);
        cardPlayPauseIcon.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        LinearLayout.LayoutParams ppiLp = new LinearLayout.LayoutParams(dp(16), dp(16));
        ppiLp.setMarginEnd(dp(5));
        cardPlayPauseBtn.addView(cardPlayPauseIcon, ppiLp);

        cardPlayPauseLabel = new TextView(this);
        cardPlayPauseLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        cardPlayPauseLabel.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardPlayPauseLabel.setSingleLine(true);
        cardPlayPauseBtn.addView(cardPlayPauseLabel, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        LinearLayout.LayoutParams ppBtnLp = new LinearLayout.LayoutParams(
            0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.3f
        );
        ppBtnLp.setMarginEnd(dp(6));
        controlsRow.addView(cardPlayPauseBtn, ppBtnLp);

        cardResetBtn = new LinearLayout(this);
        cardResetBtn.setOrientation(LinearLayout.HORIZONTAL);
        cardResetBtn.setGravity(Gravity.CENTER);
        cardResetBtn.setPadding(dp(8), dp(10), dp(8), dp(10));
        cardResetBtn.setOnClickListener(v -> resetTimerInternal());

        cardResetIcon = new ImageView(this);
        cardResetIcon.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        cardResetIcon.setImageResource(R.drawable.ic_float_reset);
        LinearLayout.LayoutParams riLp = new LinearLayout.LayoutParams(dp(15), dp(15));
        riLp.setMarginEnd(dp(4));
        cardResetBtn.addView(cardResetIcon, riLp);

        cardResetLabel = new TextView(this);
        cardResetLabel.setText("Reset");
        cardResetLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        cardResetLabel.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardResetLabel.setSingleLine(true);
        cardResetBtn.addView(cardResetLabel, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        LinearLayout.LayoutParams resetLp = new LinearLayout.LayoutParams(
            0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
        );
        controlsRow.addView(cardResetBtn, resetLp);

        cardAddMinBtn = new TextView(this);
        cardAddMinBtn.setText("+1m");
        cardAddMinBtn.setGravity(Gravity.CENTER);
        cardAddMinBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        cardAddMinBtn.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardAddMinBtn.setSingleLine(true);
        cardAddMinBtn.setPadding(dp(10), dp(10), dp(10), dp(10));
        cardAddMinBtn.setOnClickListener(v -> addOneMinuteInternal());
        LinearLayout.LayoutParams addLp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        );
        addLp.setMarginStart(dp(6));
        controlsRow.addView(cardAddMinBtn, addLp);

        // 3. FOOTER ROW: Alert Cue quick toggle | Dedicated "Open App" button
        LinearLayout footerRow = new LinearLayout(this);
        footerRow.setOrientation(LinearLayout.HORIZONTAL);
        footerRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams footerLp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        );
        footerLp.topMargin = dp(8);
        cardContainer.addView(footerRow, footerLp);

        cardAlertCueBtn = new LinearLayout(this);
        cardAlertCueBtn.setOrientation(LinearLayout.HORIZONTAL);
        cardAlertCueBtn.setGravity(Gravity.CENTER_VERTICAL);
        cardAlertCueBtn.setPadding(dp(10), dp(8), dp(10), dp(8));
        cardAlertCueBtn.setOnClickListener(v -> cycleAlertCueInternal());

        cardAlertCueIcon = new ImageView(this);
        cardAlertCueIcon.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        LinearLayout.LayoutParams aciLp = new LinearLayout.LayoutParams(dp(15), dp(15));
        aciLp.setMarginEnd(dp(6));
        cardAlertCueBtn.addView(cardAlertCueIcon, aciLp);

        cardAlertCueLabel = new TextView(this);
        cardAlertCueLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        cardAlertCueLabel.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardAlertCueLabel.setSingleLine(true);
        cardAlertCueBtn.addView(cardAlertCueLabel, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        LinearLayout.LayoutParams cueBtnLp = new LinearLayout.LayoutParams(
            0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
        );
        cueBtnLp.setMarginEnd(dp(6));
        footerRow.addView(cardAlertCueBtn, cueBtnLp);

        cardOpenAppBtn = new LinearLayout(this);
        cardOpenAppBtn.setOrientation(LinearLayout.HORIZONTAL);
        cardOpenAppBtn.setGravity(Gravity.CENTER);
        cardOpenAppBtn.setPadding(dp(10), dp(8), dp(10), dp(8));
        cardOpenAppBtn.setOnClickListener(v -> {
            setExpanded(false);
            openAppToTimer();
        });

        cardOpenAppIcon = new ImageView(this);
        cardOpenAppIcon.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        cardOpenAppIcon.setImageResource(R.drawable.ic_float_open);
        LinearLayout.LayoutParams oaiLp = new LinearLayout.LayoutParams(dp(14), dp(14));
        oaiLp.setMarginEnd(dp(5));
        cardOpenAppBtn.addView(cardOpenAppIcon, oaiLp);

        cardOpenAppLabel = new TextView(this);
        cardOpenAppLabel.setText("Open App");
        cardOpenAppLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        cardOpenAppLabel.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        cardOpenAppLabel.setSingleLine(true);
        cardOpenAppBtn.addView(cardOpenAppLabel, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        footerRow.addView(cardOpenAppBtn, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ));
    }

    private void syncPulse(ObjectAnimator anim, View dot, boolean pulse) {
        if (pulse) {
            if (anim != null && !anim.isStarted()) {
                anim.start();
            }
        } else {
            if (anim != null) {
                anim.cancel();
            }
            if (dot != null) {
                dot.setAlpha(0.75f);
            }
        }
    }

    private GradientDrawable roundedRect(int fill, int radiusDp, int strokeColor, int strokeDp) {
        GradientDrawable gd = new GradientDrawable();
        gd.setCornerRadius(dp(radiusDp));
        gd.setColor(fill);
        if (strokeDp > 0) {
            gd.setStroke(dp(strokeDp), strokeColor);
        }
        return gd;
    }

    private void renderOverlay() {
        if (rootFrame == null) return;

        String mode;
        boolean running;
        long target;
        long elapsed;
        boolean alarmActive;
        boolean soundOn;
        boolean hapticsOn;
        int accent = sAccentColor;
        boolean dark = sIsDark;
        synchronized (STATE_LOCK) {
            mode = sMode;
            running = sRunning;
            target = sTargetDurationMs;
            elapsed = getCurrentElapsedMsLocked();
            alarmActive = isAlarmActiveLocked();
            soundOn = sSoundEnabled;
            hapticsOn = sHapticsEnabled;
        }

        boolean isCountdown = "countdown".equals(mode);
        boolean isOvertime = isCountdown && elapsed >= target && sHasStartedOnce;
        boolean shouldBlink = alarmActive || (isOvertime && running);

        // Include running, alarmActive, AND isOvertime distinctly so overtime Pause/Resume ALWAYS re-renders!
        String stateKey = (isExpanded ? "E" : "C")
            + ":" + mode
            + ":" + running
            + ":" + alarmActive
            + ":" + isOvertime
            + ":" + dark
            + ":" + accent
            + ":" + soundOn
            + ":" + hapticsOn;

        if (!stateKey.equals(lastRenderedKey)) {
            lastRenderedKey = stateKey;

            int surface = dark ? Color.parseColor("#11151E") : Color.parseColor("#FFFFFF");
            int chipBg = dark ? Color.parseColor("#1E2532") : Color.parseColor("#F1F3F7");
            int stroke = isOvertime
                ? ALERT_RED
                : (dark ? Color.argb(42, 255, 255, 255) : Color.argb(28, 15, 23, 42));
            int ink = isOvertime
                ? ALERT_RED
                : (dark ? Color.parseColor("#F5F7FA") : Color.parseColor("#111315"));
            int muted = dark ? Color.parseColor("#9BA3B1") : Color.parseColor("#6B7280");
            int dotColor = alarmActive
                ? Color.WHITE
                : (isOvertime ? ALERT_RED : (running ? accent : muted));

            // Render collapsed pill
            GradientDrawable pillDotBg = new GradientDrawable();
            pillDotBg.setShape(GradientDrawable.OVAL);
            GradientDrawable pillBtnCircle = new GradientDrawable();
            pillBtnCircle.setShape(GradientDrawable.OVAL);

            if (alarmActive) {
                pillBgDrawable = roundedRect(accent, 999, Color.WHITE, 2);
                pillContainer.setBackground(pillBgDrawable);
                pillDotBg.setColor(Color.WHITE);
                pillTimeText.setTextColor(Color.WHITE);
                pillDismissBtn.setTextColor(accent);
                pillDismissBtn.setVisibility(View.VISIBLE);
                pillBtnCircle.setColor(Color.argb(56, 255, 255, 255));
                pillPlayPauseBtn.setBackground(pillBtnCircle);
                pillPlayPauseBtn.setColorFilter(Color.WHITE);
            } else {
                pillBgDrawable = roundedRect(surface, 999, stroke, isOvertime ? 2 : 1);
                pillContainer.setBackground(pillBgDrawable);
                pillDotBg.setColor(dotColor);
                pillTimeText.setTextColor(ink);
                pillDismissBtn.setVisibility(View.GONE);
                pillBtnCircle.setColor(isOvertime && running ? accent : chipBg);
                pillPlayPauseBtn.setBackground(pillBtnCircle);
                pillPlayPauseBtn.setColorFilter(isOvertime && running ? Color.WHITE : ink);
            }
            pillDotView.setBackground(pillDotBg);
            pillPlayPauseBtn.setImageResource(running ? R.drawable.ic_float_pause : R.drawable.ic_float_play);

            // Render expanded card
            cardBgDrawable = roundedRect(
                surface, 20, alarmActive ? accent : stroke, (alarmActive || isOvertime) ? 2 : 1
            );
            cardContainer.setBackground(cardBgDrawable);

            GradientDrawable cardDotBg = new GradientDrawable();
            cardDotBg.setShape(GradientDrawable.OVAL);
            cardDotBg.setColor(alarmActive ? accent : dotColor);
            cardDotView.setBackground(cardDotBg);

            String modeText = isCountdown ? "COUNTDOWN" : "STOPWATCH";
            if (alarmActive) {
                cardModeLabel.setText(running ? "TIME'S UP!" : "TIME'S UP! · PAUSED");
                cardModeLabel.setTextColor(accent);
            } else if (isOvertime) {
                cardModeLabel.setText(running ? "OVERTIME" : "OVERTIME · PAUSED");
                cardModeLabel.setTextColor(ALERT_RED);
            } else {
                cardModeLabel.setText(running ? modeText : (modeText + " · PAUSED"));
                cardModeLabel.setTextColor(muted);
            }
            cardTimeText.setTextColor(alarmActive ? accent : ink);

            cardCollapseBtn.setBackground(roundedRect(chipBg, 999, 0, 0));
            cardCollapseBtn.setColorFilter(ink);
            cardCloseBtn.setBackground(roundedRect(chipBg, 999, 0, 0));
            cardCloseBtn.setColorFilter(muted);

            if (alarmActive) {
                cardDismissBtn.setBackground(roundedRect(accent, 12, 0, 0));
                cardDismissBtn.setTextColor(Color.WHITE);
                cardDismissBtn.setVisibility(View.VISIBLE);
            } else {
                cardDismissBtn.setVisibility(View.GONE);
            }

            // Quick Controls row (Pause/Resume works identically in overtime!)
            cardPlayPauseBtn.setBackground(roundedRect(running ? (isOvertime ? ALERT_RED : accent) : accent, 12, 0, 0));
            cardPlayPauseIcon.setImageResource(running ? R.drawable.ic_float_pause : R.drawable.ic_float_play);
            cardPlayPauseIcon.setColorFilter(Color.WHITE);
            cardPlayPauseLabel.setText(running ? "Pause" : (elapsed > 0 ? "Resume" : "Start"));
            cardPlayPauseLabel.setTextColor(Color.WHITE);

            // Smart Reset / Stop button: becomes "Stop" (with square Stop icon) during alert or overtime
            boolean isAlertOrOvertime = alarmActive || isOvertime;
            if (isAlertOrOvertime) {
                cardResetBtn.setBackground(roundedRect(dark ? Color.parseColor("#3B161B") : Color.parseColor("#FEE2E2"), 12, ALERT_RED, 1));
                cardResetIcon.setImageResource(R.drawable.ic_float_stop);
                cardResetIcon.setColorFilter(ALERT_RED);
                cardResetLabel.setText("Stop");
                cardResetLabel.setTextColor(ALERT_RED);
            } else {
                cardResetBtn.setBackground(roundedRect(chipBg, 12, 0, 0));
                cardResetIcon.setImageResource(R.drawable.ic_float_reset);
                cardResetIcon.setColorFilter(ink);
                cardResetLabel.setText("Reset");
                cardResetLabel.setTextColor(ink);
            }

            if (isCountdown) {
                cardAddMinBtn.setVisibility(View.VISIBLE);
                cardAddMinBtn.setBackground(roundedRect(chipBg, 12, 0, 0));
                cardAddMinBtn.setTextColor(accent);
            } else {
                cardAddMinBtn.setVisibility(View.GONE);
            }

            // Alert Cue toggle button
            cardAlertCueBtn.setBackground(roundedRect(chipBg, 12, 0, 0));
            if (soundOn && hapticsOn) {
                cardAlertCueIcon.setImageResource(R.drawable.ic_float_bell);
                cardAlertCueIcon.setColorFilter(accent);
                cardAlertCueLabel.setText("Sound + Vib");
                cardAlertCueLabel.setTextColor(ink);
            } else if (!soundOn && hapticsOn) {
                cardAlertCueIcon.setImageResource(R.drawable.ic_float_vibrate);
                cardAlertCueIcon.setColorFilter(accent);
                cardAlertCueLabel.setText("Vibrate");
                cardAlertCueLabel.setTextColor(ink);
            } else {
                cardAlertCueIcon.setImageResource(R.drawable.ic_float_bell_off);
                cardAlertCueIcon.setColorFilter(muted);
                cardAlertCueLabel.setText("Silent");
                cardAlertCueLabel.setTextColor(muted);
            }

            // Open App button
            cardOpenAppBtn.setBackground(roundedRect(chipBg, 12, stroke, 1));
            cardOpenAppIcon.setColorFilter(ink);
            cardOpenAppLabel.setTextColor(ink);

            syncPulse(pillDotPulse, pillDotView, !isExpanded && (running || alarmActive));
            syncPulse(cardDotPulse, cardDotView, isExpanded && (running || alarmActive));

            if (shouldBlink) {
                startAlertBlink(alarmActive, accent, dark);
            } else {
                stopAlertBlink();
            }
        }

        String displayClock;
        if (isCountdown) {
            if (isOvertime) {
                displayClock = "+" + formatDuration(elapsed - target);
            } else {
                displayClock = formatDuration(Math.max(0L, target - elapsed));
            }
        } else {
            displayClock = formatDuration(elapsed);
        }

        pillTimeText.setText(alarmActive ? "Time's Up!" : displayClock);
        cardTimeText.setText(displayClock);
    }

    private void removeOverlay() {
        stopAlertBlink();
        if (pillDotPulse != null) pillDotPulse.cancel();
        if (cardDotPulse != null) cardDotPulse.cancel();
        if (rootFrame != null && windowManager != null) {
            try {
                windowManager.removeView(rootFrame);
            } catch (Exception ignored) {
            }
        }
        rootFrame = null;
        pillContainer = null;
        pillBgDrawable = null;
        cardContainer = null;
        cardBgDrawable = null;
        overlayShowing = false;
        lastRenderedKey = "";
    }

    private String formatDuration(long ms) {
        long totalSecs = Math.max(0L, ms / 1000L);
        long hours = totalSecs / 3600L;
        long mins = (totalSecs % 3600L) / 60L;
        long secs = totalSecs % 60L;
        if (hours > 0) {
            return String.format(Locale.US, "%d:%02d:%02d", hours, mins, secs);
        }
        return String.format(Locale.US, "%02d:%02d", mins, secs);
    }

    private void openAppToTimer() {
        Intent launch = new Intent(this, MainActivity.class);
        launch.addFlags(
            Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
                | Intent.FLAG_ACTIVITY_SINGLE_TOP
        );
        launch.putExtra("openTab", "timer");
        startActivity(launch);
    }

    private void createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && notificationManager != null) {
            NotificationChannel ongoing = new NotificationChannel(
                CHANNEL_ONGOING_ID,
                "Active Timer",
                NotificationManager.IMPORTANCE_LOW
            );
            ongoing.setDescription("Ongoing floating timer and stopwatch status");
            ongoing.setSound(null, null);
            ongoing.enableVibration(false);
            ongoing.setShowBadge(false);
            notificationManager.createNotificationChannel(ongoing);

            NotificationChannel alarm = new NotificationChannel(
                CHANNEL_ALARM_ID,
                "Timer Alerts",
                NotificationManager.IMPORTANCE_HIGH
            );
            alarm.setDescription("High-priority countdown finished alert with Dismiss button");
            alarm.setSound(null, null);
            alarm.enableVibration(false);
            alarm.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
            notificationManager.createNotificationChannel(alarm);
        }
    }

    private PendingIntent servicePendingIntent(String action, int reqCode) {
        Intent intent = new Intent(this, FloatingTimerService.class);
        intent.setAction(action);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        return PendingIntent.getService(this, reqCode, intent, flags);
    }

    private PendingIntent openAppPendingIntent() {
        Intent launch = new Intent(this, MainActivity.class);
        launch.addFlags(
            Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
                | Intent.FLAG_ACTIVITY_SINGLE_TOP
        );
        launch.putExtra("openTab", "timer");
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        return PendingIntent.getActivity(this, 200, launch, flags);
    }

    private Notification buildOngoingNotification() {
        String mode;
        boolean running;
        long target;
        long elapsed;
        boolean alarmActive;
        synchronized (STATE_LOCK) {
            mode = sMode;
            running = sRunning;
            target = sTargetDurationMs;
            elapsed = getCurrentElapsedMsLocked();
            alarmActive = isAlarmActiveLocked();
        }
        boolean isCountdown = "countdown".equals(mode);
        boolean isOvertime = isCountdown && elapsed >= target && sHasStartedOnce;
        String label = isCountdown ? "Countdown" : "Stopwatch";
        String clockText;
        if (alarmActive) {
            clockText = "Time's Up!";
        } else if (isCountdown) {
            clockText = isOvertime
                ? "+" + formatDuration(elapsed - target) + " OT"
                : formatDuration(Math.max(0L, target - elapsed));
        } else {
            clockText = formatDuration(elapsed);
        }

        NotificationCompat.Builder builder = new NotificationCompat.Builder(this, CHANNEL_ONGOING_ID)
            .setSmallIcon(R.drawable.ic_float_timer_notif)
            .setContentTitle(label + " · " + clockText)
            .setContentText(running ? "Tap to return to Tally + Timer" : "Paused · Tap to open")
            .setContentIntent(openAppPendingIntent())
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setSilent(true)
            .setColor(sAccentColor)
            .setPriority(NotificationCompat.PRIORITY_LOW);

        if (alarmActive) {
            builder.addAction(0, "Dismiss", servicePendingIntent(ACTION_DISMISS_ALARM, 11));
        } else {
            builder.addAction(0, running ? "Pause" : "Resume", servicePendingIntent(ACTION_TOGGLE_PAUSE, 12));
        }
        builder.addAction(0, "Close", servicePendingIntent(ACTION_STOP, 13));
        return builder.build();
    }

    private void updateOngoingNotification(boolean force) {
        if (notificationManager == null) return;
        long now = SystemClock.elapsedRealtime();
        if (!force && now - lastNotifUpdateMs < 950L) return;
        lastNotifUpdateMs = now;
        try {
            notificationManager.notify(NOTIF_ONGOING_ID, buildOngoingNotification());
        } catch (Exception ignored) {
        }
    }

    private void sendAlarmNotification() {
        if (notificationManager == null) return;
        NotificationCompat.Builder builder = new NotificationCompat.Builder(this, CHANNEL_ALARM_ID)
            .setSmallIcon(R.drawable.ic_float_timer_notif)
            .setContentTitle("Time's Up!")
            .setContentText("Countdown finished · Tap Dismiss to stop alert")
            .setContentIntent(openAppPendingIntent())
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setOngoing(true)
            .setAutoCancel(false)
            .setColor(sAccentColor)
            .setDeleteIntent(servicePendingIntent(ACTION_DISMISS_ALARM, 22))
            .addAction(0, "Dismiss", servicePendingIntent(ACTION_DISMISS_ALARM, 21));

        try {
            notificationManager.notify(NOTIF_ALARM_ID, builder.build());
        } catch (Exception ignored) {
        }
    }

    private void cancelAlarmNotification() {
        if (notificationManager != null) {
            notificationManager.cancel(NOTIF_ALARM_ID);
        }
    }

    private void startForegroundCompat(Notification notification) {
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(
                    NOTIF_ONGOING_ID,
                    notification,
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
                );
            } else {
                startForeground(NOTIF_ONGOING_ID, notification);
            }
        } catch (Exception ignored) {
            try {
                startForeground(NOTIF_ONGOING_ID, notification);
            } catch (Exception ignored2) {
            }
        }
    }

    @SuppressWarnings("deprecation")
    private void stopForegroundCompat() {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                stopForeground(STOP_FOREGROUND_REMOVE);
            } else {
                stopForeground(true);
            }
        } catch (Exception ignored) {
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onDestroy() {
        serviceRunning = false;
        handler.removeCallbacks(tickRunnable);
        stopAlarm();
        stopAlertBlink();
        cancelAlarmNotification();
        removeOverlay();
        releaseWakeLock();
        super.onDestroy();
    }
}
"""

VECTOR_DRAWABLES = {
    "ic_float_play.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M8,5.14v13.72a1,1 0,0 0,1.52 0.85l10.6,-6.86a1,1 0,0 0,0 -1.7L9.52,4.29A1,1 0,0 0,8 5.14z" />
</vector>
""",
    "ic_float_pause.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M6,5h4v14H6zM14,5h4v14h-4z" />
</vector>
""",
    "ic_float_close.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:strokeColor="#FFFFFF"
        android:strokeWidth="2.4"
        android:strokeLineCap="round"
        android:pathData="M6,6 L18,18 M18,6 L6,18" />
</vector>
""",
    "ic_float_timer_notif.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M12,4a8,8 0,1 0,8 8,8 8,0 0,0 -8,-8zm0,14a6,6 0,1 1,6 -6,6 6,0 0,1 -6,6z" />
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M11,8h2v5h-2zM9,2h6v2H9z" />
</vector>
""",
    "ic_float_collapse.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:strokeColor="#FFFFFF"
        android:strokeWidth="2.4"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M6,15 L12,9 L18,15" />
</vector>
""",
    "ic_float_reset.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:strokeColor="#FFFFFF"
        android:strokeWidth="2.2"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M3,12a9,9 0,1 0,3 -6.7L3,8M3,3v5h5" />
</vector>
""",
    "ic_float_stop.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M6.5,5h11a1.5,1.5 0,0 1,1.5 1.5v11a1.5,1.5 0,0 1,-1.5 1.5h-11a1.5,1.5 0,0 1,-1.5 -1.5v-11a1.5,1.5 0,0 1,1.5 -1.5z" />
</vector>
""",
    "ic_float_open.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:strokeColor="#FFFFFF"
        android:strokeWidth="2.2"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M14,4h6v6M20,4L11,13M18,14v5a1,1 0,0 1,-1 1H5a1,1 0,0 1,-1 -1V7a1,1 0,0 1,1 -1h5" />
</vector>
""",
    "ic_float_bell.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:strokeColor="#FFFFFF"
        android:strokeWidth="2.1"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M18,8a6,6 0,0 0,-12 0c0,7 -3,9 -3,9h18s-3,-2 -3,-9M13.73,21a2,2 0,0 1,-3.46 0" />
</vector>
""",
    "ic_float_vibrate.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:strokeColor="#FFFFFF"
        android:strokeWidth="2.1"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M8,5h8a1,1 0,0 1,1 1v12a1,1 0,0 1,-1 1H8a1,1 0,0 1,-1 -1V6a1,1 0,0 1,1 -1zM3,9l1.5,1.5L3,12l1.5,1.5L3,15M21,9l-1.5,1.5L21,12l-1.5,1.5L21,15" />
</vector>
""",
    "ic_float_bell_off.xml": """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:strokeColor="#FFFFFF"
        android:strokeWidth="2.1"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M13.73,21a2,2 0,0 1,-3.46 0M18.63,13A17.89,17.89 0,0 1,18 8M6.26,6.26A5.86,5.86 0,0 0,6 8c0,7 -3,9 -3,9h14M18,8a6,6 0,0 0,-9.33 -5M2,2l20,20" />
</vector>
""",
}


def patch_main_activity() -> None:
    if not MAIN_JAVA_CANDIDATES:
        raise FileNotFoundError("Could not locate MainActivity.java under android/app/src/main/java")
    target = MAIN_JAVA_CANDIDATES[0]
    target.write_text(MAIN_ACTIVITY_CONTENT, encoding="utf-8")
    print(f"Patched {target}")

    PACKAGE_DIR.mkdir(parents=True, exist_ok=True)
    service_path = PACKAGE_DIR / "FloatingTimerService.java"
    service_path.write_text(FLOATING_SERVICE_CONTENT, encoding="utf-8")
    print(f"Wrote {service_path}")


def write_vector_drawables() -> None:
    drawable_dir = ANDROID_RES / "drawable"
    drawable_dir.mkdir(parents=True, exist_ok=True)
    for filename, xml_content in VECTOR_DRAWABLES.items():
        (drawable_dir / filename).write_text(xml_content, encoding="utf-8")
    print(f"Wrote {len(VECTOR_DRAWABLES)} floating overlay vector drawables")


def patch_manifest() -> None:
    manifest_path = ANDROID_MAIN / "AndroidManifest.xml"
    if not manifest_path.exists():
        print("AndroidManifest.xml not found, skipping manifest patch")
        return
    content = manifest_path.read_text(encoding="utf-8")

    # Enforce android:launchMode="singleTop" on MainActivity so reopening from overlay never recreates/resets it
    ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
    ET.register_namespace("tools", "http://schemas.android.com/tools")
    android_ns = "{http://schemas.android.com/apk/res/android}"
    root = ET.fromstring(content)

    app_el = root.find("application")
    if app_el is not None:
        for activity in app_el.findall("activity"):
            act_name = activity.get(f"{android_ns}name", "")
            if act_name.endswith("MainActivity"):
                activity.set(f"{android_ns}launchMode", "singleTop")

        existing_service = any(
            srv.get(f"{android_ns}name", "").endswith("FloatingTimerService")
            for srv in app_el.findall("service")
        )
        if not existing_service:
            srv_el = ET.SubElement(
                app_el,
                "service",
                {
                    f"{android_ns}name": ".FloatingTimerService",
                    f"{android_ns}enabled": "true",
                    f"{android_ns}exported": "false",
                    f"{android_ns}foregroundServiceType": "specialUse",
                },
            )
            ET.SubElement(
                srv_el,
                "property",
                {
                    f"{android_ns}name": "android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE",
                    f"{android_ns}value": "Floating timer overlay and background countdown alarm",
                },
            )

    permissions = [
        "android.permission.VIBRATE",
        "android.permission.SYSTEM_ALERT_WINDOW",
        "android.permission.FOREGROUND_SERVICE",
        "android.permission.FOREGROUND_SERVICE_SPECIAL_USE",
        "android.permission.POST_NOTIFICATIONS",
        "android.permission.WAKE_LOCK",
    ]
    existing_perms = {el.get(f"{android_ns}name") for el in root.findall("uses-permission")}
    for perm in permissions:
        if perm not in existing_perms:
            ET.SubElement(root, "uses-permission", {f"{android_ns}name": perm})

    tree = ET.ElementTree(root)
    ET.indent(tree, space="    ")
    manifest_path.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        + ET.tostring(root, encoding="unicode")
        + "\n",
        encoding="utf-8",
    )
    print("Patched AndroidManifest.xml with singleTop launchMode, overlay permissions, and FloatingTimerService")


def patch_styles() -> None:
    styles_path = ANDROID_RES / "values" / "styles.xml"
    if not styles_path.exists():
        print("styles.xml not found, skipping status bar style patch")
        return

    xml_text = styles_path.read_text(encoding="utf-8")
    ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
    ET.register_namespace("tools", "http://schemas.android.com/tools")
    root = ET.fromstring(xml_text)

    tools_ns = "{http://schemas.android.com/tools}"
    desired_items_base = [
        ("android:windowBackground", "#F8F9FB", None),
        ("android:statusBarColor", "#F8F9FB", None),
        ("android:navigationBarColor", "#F8F9FB", None),
        ("android:windowLightStatusBar", "true", "23"),
        ("android:windowLightNavigationBar", "true", "27"),
        ("android:windowOptOutEdgeToEdgeEnforcement", "true", "35"),
    ]
    desired_items_launch = desired_items_base + [
        ("windowSplashScreenBackground", "#F8F9FB", None),
        ("windowSplashScreenAnimatedIcon", "@drawable/ic_splash_logo", None),
        ("postSplashScreenTheme", "@style/AppTheme.NoActionBar", None),
    ]

    for style in root.findall("style"):
        name = style.get("name", "")
        items_to_set = None
        if name == "AppTheme.NoActionBar":
            items_to_set = desired_items_base
        elif name == "AppTheme.NoActionBarLaunch":
            items_to_set = desired_items_launch
        if items_to_set:
            existing = {item.get("name"): item for item in style.findall("item")}
            for item_name, value, target_api in items_to_set:
                if item_name in existing:
                    el = existing[item_name]
                    el.text = value
                else:
                    el = ET.SubElement(style, "item", {"name": item_name})
                    el.text = value
                if target_api:
                    el.set(f"{tools_ns}targetApi", target_api)

    tree = ET.ElementTree(root)
    ET.indent(tree, space="    ")
    styles_path.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        + ET.tostring(root, encoding="unicode")
        + "\n",
        encoding="utf-8",
    )
    print("Patched styles.xml with adaptive light launch status/navigation bars")


def make_round_icon(img: Image.Image, size: int) -> Image.Image:
    resized = img.resize((size, size), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(resized, (0, 0), mask)
    return out


def update_icons() -> None:
    base_path = ROOT / "public" / "pwa-512x512.png"
    maskable_path = ROOT / "public" / "pwa-maskable-512x512.png"
    base_img = Image.open(base_path).convert("RGBA")
    maskable_img = Image.open(maskable_path).convert("RGBA")

    legacy_sizes = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    fg_sizes = {
        "mipmap-mdpi": 108,
        "mipmap-hdpi": 162,
        "mipmap-xhdpi": 216,
        "mipmap-xxhdpi": 324,
        "mipmap-xxxhdpi": 432,
    }

    for folder, size in legacy_sizes.items():
        out_dir = ANDROID_RES / folder
        out_dir.mkdir(parents=True, exist_ok=True)
        base_img.resize((size, size), Image.Resampling.LANCZOS).save(out_dir / "ic_launcher.png")
        make_round_icon(base_img, size).save(out_dir / "ic_launcher_round.png")

    for folder, size in fg_sizes.items():
        out_dir = ANDROID_RES / folder
        out_dir.mkdir(parents=True, exist_ok=True)
        maskable_img.resize((size, size), Image.Resampling.LANCZOS).save(
            out_dir / "ic_launcher_foreground.png"
        )

    values_dir = ANDROID_RES / "values"
    values_dir.mkdir(parents=True, exist_ok=True)
    bg_xml = values_dir / "ic_launcher_background.xml"
    bg_xml.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<resources>\n"
        '    <color name="ic_launcher_background">#EF4811</color>\n'
        "</resources>\n",
        encoding="utf-8",
    )
    print("Updated Android launcher and adaptive icons")


def patch_strings() -> None:
    strings_path = ANDROID_RES / "values" / "strings.xml"
    if not strings_path.exists():
        print("strings.xml not found, skipping app name patch")
        return
    tree = ET.parse(strings_path)
    root = tree.getroot()
    updated = False
    for el in root.findall("string"):
        if el.get("name") in ("app_name", "title_activity_main"):
            el.text = "Tally + Timer"
            updated = True
    if updated:
        ET.indent(tree, space="    ")
        strings_path.write_text(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            + ET.tostring(root, encoding="unicode")
            + "\n",
            encoding="utf-8",
        )
        print("Updated strings.xml app_name to Tally + Timer")


def update_splash_assets() -> None:
    """Replace Capacitor's default blue X splash with a clean #F8F9FB + circular Tally + Timer logo."""
    base_img = Image.open(ROOT / "public" / "pwa-512x512.png").convert("RGBA")
    bg_color = (248, 249, 251, 255)  # #F8F9FB

    # Safe-zone Android 12+ splash icon (432x432 transparent canvas, 224px centered circle = 52% diameter)
    splash_icon_size = 432
    mark_size = 224
    splash_icon = Image.new("RGBA", (splash_icon_size, splash_icon_size), (0, 0, 0, 0))
    round_mark = make_round_icon(base_img, mark_size)
    offset = (splash_icon_size - mark_size) // 2
    splash_icon.paste(round_mark, (offset, offset), round_mark)
    drawable_dir = ANDROID_RES / "drawable"
    drawable_dir.mkdir(parents=True, exist_ok=True)
    splash_icon.save(drawable_dir / "ic_splash_logo.png")

    # Overwrite every existing Capacitor splash.png (portrait, landscape, and default)
    splash_files = list(ANDROID_RES.rglob("splash.png"))
    for sp in splash_files:
        try:
            with Image.open(sp) as old_img:
                w, h = old_img.size
        except Exception:
            w, h = 1080, 1920
        canvas = Image.new("RGBA", (w, h), bg_color)
        emblem_size = max(72, int(min(w, h) * 0.24))
        emblem = make_round_icon(base_img, emblem_size)
        canvas.paste(emblem, ((w - emblem_size) // 2, (h - emblem_size) // 2), emblem)
        canvas.convert("RGB").save(sp)

    print(f"Replaced {len(splash_files)} splash.png drawables and created ic_splash_logo.png")


if __name__ == "__main__":
    patch_main_activity()
    write_vector_drawables()
    patch_manifest()
    patch_styles()
    patch_strings()
    update_icons()
    update_splash_assets()
