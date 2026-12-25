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
        String nativeState = FloatingTimerService.buildStateJson();
        if (nativeState != null && !nativeState.isEmpty()) {
            emitJsEvent("tpt:native-timer-action", nativeState);
        }
    }

    @Override
    public void onDestroy() {
        if (activeInstance == this) {
            activeInstance = null;
        }
        super.onDestroy();
    }

    private void handleIncomingIntent(Intent intent) {
        if (intent == null) return;
        if ("timer".equals(intent.getStringExtra("openTab"))) {
            intent.removeExtra("openTab");
            emitJsEvent("tpt:open-timer-tab", "{}");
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
            if (!FloatingTimerService.isServiceRunning()) {
                // Start background alarm service automatically if a countdown/stopwatch is running
                try {
                    JSONObject obj = new JSONObject(jsonState != null ? jsonState : "{}");
                    if (obj.optBoolean("running", false)) {
                        runOnUiThread(() -> {
                            ensureNotificationPermission();
                            startOverlayService(jsonState, FloatingTimerService.ACTION_SYNC);
                        });
                    }
                } catch (Exception ignored) {
                }
                return;
            }
            runOnUiThread(() -> startOverlayService(jsonState, FloatingTimerService.ACTION_SYNC));
        }

        @JavascriptInterface
        public void stopFloatingTimer() {
            runOnUiThread(() -> {
                Intent intent = new Intent(MainActivity.this, FloatingTimerService.class);
                intent.setAction(FloatingTimerService.ACTION_STOP);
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

import android.animation.ObjectAnimator;
import android.animation.ValueAnimator;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;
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
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.core.app.NotificationCompat;
import java.util.Locale;
import org.json.JSONObject;

public class FloatingTimerService extends Service {
    public static final String ACTION_START = "com.tallyplustimer.app.action.FLOATING_START";
    public static final String ACTION_SYNC = "com.tallyplustimer.app.action.FLOATING_SYNC";
    public static final String ACTION_TOGGLE_PAUSE = "com.tallyplustimer.app.action.TOGGLE_PAUSE";
    public static final String ACTION_DISMISS_ALARM = "com.tallyplustimer.app.action.DISMISS_ALARM";
    public static final String ACTION_HIDE_OVERLAY = "com.tallyplustimer.app.action.HIDE_OVERLAY";
    public static final String ACTION_STOP = "com.tallyplustimer.app.action.STOP";
    public static final String EXTRA_STATE_JSON = "state_json";

    private static final String CHANNEL_ONGOING_ID = "tpt_timer_ongoing_v1";
    private static final String CHANNEL_ALARM_ID = "tpt_timer_alarm_v1";
    private static final int NOTIF_ONGOING_ID = 1001;
    private static final int NOTIF_ALARM_ID = 1002;
    private static final int DEFAULT_ACCENT = Color.parseColor("#FF5A1F");
    private static final int ALERT_RED = Color.parseColor("#DC2626");

    private static volatile boolean serviceRunning = false;
    private static volatile boolean overlayShowing = false;
    private static volatile String sMode = "countdown";
    private static volatile boolean sRunning = false;
    private static volatile long sTargetDurationMs = 180_000L;
    private static volatile long sAccumulatedMs = 0L;
    private static volatile long sAnchorElapsedRealtime = 0L;
    private static volatile long sAnchorWallClockMs = 0L;
    private static volatile boolean sAlarmTriggered = false;
    private static volatile boolean sAlarmDismissed = false;
    private static volatile boolean sHasStartedOnce = false;

    private WindowManager windowManager;
    private WindowManager.LayoutParams overlayParams;
    private View overlayView;
    private LinearLayout pillContainer;
    private View dotView;
    private ObjectAnimator dotPulse;
    private TextView timeText;
    private ImageView playPauseBtn;
    private TextView dismissBtn;
    private ImageView closeBtn;

    private Handler handler;
    private Runnable tickRunnable;
    private MediaPlayer alarmPlayer;
    private PowerManager.WakeLock wakeLock;
    private NotificationManager notificationManager;

    private int accentColor = DEFAULT_ACCENT;
    private boolean isDark = false;
    private boolean soundEnabled = true;
    private boolean hapticsEnabled = true;
    private boolean wantOverlay = false;
    private String lastRenderedMode = "";
    private long lastNotifUpdateMs = 0L;

    public static boolean isServiceRunning() {
        return serviceRunning;
    }

    public static boolean isOverlayShowing() {
        return overlayShowing;
    }

    public static String buildStateJson() {
        if (!sHasStartedOnce) return null;
        try {
            JSONObject obj = new JSONObject();
            obj.put("mode", sMode);
            obj.put("running", sRunning);
            obj.put("targetDurationMs", sTargetDurationMs);
            obj.put("accumulatedMs", getCurrentElapsedMs());
            obj.put("overlayVisible", overlayShowing);
            obj.put("alarmTriggered", sAlarmTriggered);
            obj.put("alarmDismissed", sAlarmDismissed);
            obj.put("serviceRunning", serviceRunning);
            obj.put("updatedAt", System.currentTimeMillis());
            return obj.toString();
        } catch (Exception e) {
            return null;
        }
    }

    private static long getCurrentElapsedMs() {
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
                handler.postDelayed(this, 200L);
            }
        };
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : null;
        String json = intent != null ? intent.getStringExtra(EXTRA_STATE_JSON) : null;

        if (ACTION_STOP.equals(action)) {
            stopAlarm();
            cancelAlarmNotification();
            removeOverlay();
            releaseWakeLock();
            sRunning = false;
            sAlarmTriggered = false;
            sAlarmDismissed = false;
            sHasStartedOnce = false;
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
            wantOverlay = false;
            removeOverlay();
            broadcastStateToApp("overlay_hidden");
            if (!sRunning && !sAlarmTriggered) {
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
            applyIncomingJson(json);
        }

        if (ACTION_START.equals(action)) {
            wantOverlay = true;
            startForegroundCompat(buildOngoingNotification());
            if (canDrawOverlay()) {
                ensureOverlayView();
                renderOverlay();
            }
        } else if (ACTION_SYNC.equals(action)) {
            startForegroundCompat(buildOngoingNotification());
            if (!sRunning && !wantOverlay && !overlayShowing && !isAlarmActive()) {
                releaseWakeLock();
                stopForegroundCompat();
                stopSelf();
                return START_NOT_STICKY;
            }
            if (wantOverlay && canDrawOverlay()) {
                ensureOverlayView();
                renderOverlay();
            }
        } else {
            startForegroundCompat(buildOngoingNotification());
        }

        syncWakeLock();
        handler.removeCallbacks(tickRunnable);
        handler.post(tickRunnable);
        updateOngoingNotification(true);
        return START_STICKY;
    }

    private void applyIncomingJson(String json) {
        try {
            JSONObject obj = new JSONObject(json);
            String newMode = "stopwatch".equals(obj.optString("mode")) ? "stopwatch" : "countdown";
            boolean newRunning = obj.optBoolean("running", false);
            long newTarget = Math.max(1000L, obj.optLong("targetDurationMs", 180_000L));
            long newAccum = Math.max(0L, obj.optLong("accumulatedMs", 0L));
            long anchorWall = obj.optLong("anchorTimestamp", 0L);

            if (newRunning && anchorWall > 0L) {
                long deltaSinceAnchor = Math.max(0L, System.currentTimeMillis() - anchorWall);
                sAccumulatedMs = newAccum + deltaSinceAnchor;
                sAnchorElapsedRealtime = SystemClock.elapsedRealtime();
                sAnchorWallClockMs = System.currentTimeMillis();
            } else {
                sAccumulatedMs = newAccum;
                sAnchorElapsedRealtime = 0L;
                sAnchorWallClockMs = 0L;
            }

            boolean wasReset = !newRunning && newAccum == 0L;
            if (wasReset || !newMode.equals(sMode) || newTarget != sTargetDurationMs) {
                stopAlarm();
                cancelAlarmNotification();
                sAlarmTriggered = false;
                sAlarmDismissed = false;
            } else if ("countdown".equals(newMode) && sAccumulatedMs < newTarget) {
                stopAlarm();
                cancelAlarmNotification();
                sAlarmTriggered = false;
                sAlarmDismissed = false;
            } else if (obj.optBoolean("overtimeAlerted", false) && !sAlarmTriggered) {
                // App already sounded the initial alert before user popped out the overlay
                sAlarmTriggered = true;
                sAlarmDismissed = true;
            }

            sMode = newMode;
            sRunning = newRunning;
            sTargetDurationMs = newTarget;
            sHasStartedOnce = true;

            String accentHex = obj.optString("accentHex", "#FF5A1F");
            try {
                accentColor = Color.parseColor(accentHex);
            } catch (IllegalArgumentException ignored) {
                accentColor = DEFAULT_ACCENT;
            }
            isDark = obj.optBoolean("isDark", false);
            soundEnabled = obj.optBoolean("soundEnabled", true);
            hapticsEnabled = obj.optBoolean("hapticsEnabled", true);
        } catch (Exception ignored) {
        }
    }

    private void onTick() {
        long elapsed = getCurrentElapsedMs();

        if ("countdown".equals(sMode) && sRunning && elapsed >= sTargetDurationMs && !sAlarmTriggered) {
            sAlarmTriggered = true;
            sAlarmDismissed = false;
            triggerAlarmAlert();
            sendAlarmNotification();
            broadcastStateToApp("alarm_triggered");
        }

        if (overlayShowing) {
            renderOverlay();
        }

        long now = SystemClock.elapsedRealtime();
        if (now - lastNotifUpdateMs >= 1000L) {
            updateOngoingNotification(false);
        }
    }

    private boolean isAlarmActive() {
        return sAlarmTriggered && !sAlarmDismissed;
    }

    private void togglePauseInternal() {
        long nowElapsed = SystemClock.elapsedRealtime();
        if (sRunning) {
            sAccumulatedMs = getCurrentElapsedMs();
            sRunning = false;
            sAnchorElapsedRealtime = 0L;
            sAnchorWallClockMs = 0L;
        } else {
            sRunning = true;
            sAnchorElapsedRealtime = nowElapsed;
            sAnchorWallClockMs = System.currentTimeMillis();
        }
        syncWakeLock();
        if (overlayShowing) renderOverlay();
        updateOngoingNotification(true);
    }

    private void dismissAlarmInternal() {
        sAlarmDismissed = true;
        stopAlarm();
        cancelAlarmNotification();
        if (overlayShowing) renderOverlay();
        updateOngoingNotification(true);
    }

    private void broadcastStateToApp(String eventName) {
        try {
            String base = buildStateJson();
            if (base == null) return;
            JSONObject obj = new JSONObject(base);
            obj.put("event", eventName);
            MainActivity.notifyJsFromService(obj.toString());
        } catch (Exception ignored) {
        }
    }

    @SuppressWarnings("deprecation")
    private void triggerAlarmAlert() {
        if (soundEnabled) {
            stopAlarm();
            try {
                Uri uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM);
                if (uri == null) {
                    uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
                }
                if (uri == null) {
                    uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE);
                }
                if (uri != null) {
                    alarmPlayer = new MediaPlayer();
                    alarmPlayer.setDataSource(this, uri);
                    AudioAttributes attrs = new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build();
                    alarmPlayer.setAudioAttributes(attrs);
                    alarmPlayer.setLooping(true);
                    alarmPlayer.prepare();
                    alarmPlayer.start();
                }
            } catch (Exception ignored) {
                stopAlarm();
            }
        }

        if (hapticsEnabled) {
            try {
                Vibrator vibrator = getDeviceVibrator();
                if (vibrator != null && vibrator.hasVibrator()) {
                    long[] pattern = new long[]{0, 450, 260, 450, 580};
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                        AudioAttributes vibAttrs = new AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_ALARM)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                            .build();
                        vibrator.vibrate(VibrationEffect.createWaveform(pattern, 0), vibAttrs);
                    } else {
                        vibrator.vibrate(pattern, 0);
                    }
                }
            } catch (Exception ignored) {
            }
        }
    }

    private void stopAlarm() {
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
        try {
            Vibrator vibrator = getDeviceVibrator();
            if (vibrator != null) {
                vibrator.cancel();
            }
        } catch (Exception ignored) {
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

    private void syncWakeLock() {
        boolean needLock = sRunning && "countdown".equals(sMode);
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

    private void ensureOverlayView() {
        if (overlayView != null || windowManager == null) return;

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

        pillContainer = new LinearLayout(this);
        pillContainer.setOrientation(LinearLayout.HORIZONTAL);
        pillContainer.setGravity(Gravity.CENTER_VERTICAL);
        pillContainer.setPadding(dp(12), dp(8), dp(8), dp(8));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            pillContainer.setElevation(dp(10));
        }

        // Pulsing status dot
        dotView = new View(this);
        LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(dp(8), dp(8));
        dotLp.setMarginEnd(dp(8));
        pillContainer.addView(dotView, dotLp);

        dotPulse = ObjectAnimator.ofFloat(dotView, "alpha", 1f, 0.25f);
        dotPulse.setDuration(700L);
        dotPulse.setRepeatMode(ValueAnimator.REVERSE);
        dotPulse.setRepeatCount(ValueAnimator.INFINITE);

        // Live time text (tabular nums monospace)
        timeText = new TextView(this);
        timeText.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        timeText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        timeText.setSingleLine(true);
        timeText.setFontFeatureSettings("tnum");
        timeText.setPadding(0, dp(2), dp(10), dp(2));
        LinearLayout.LayoutParams timeLp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        );
        pillContainer.addView(timeText, timeLp);

        // Dismiss pill button (shown during Time's Up!)
        dismissBtn = new TextView(this);
        dismissBtn.setText("Dismiss");
        dismissBtn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        dismissBtn.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        dismissBtn.setPadding(dp(10), dp(5), dp(10), dp(5));
        dismissBtn.setTextColor(DEFAULT_ACCENT);
        GradientDrawable dismissBg = new GradientDrawable();
        dismissBg.setCornerRadius(dp(999));
        dismissBg.setColor(Color.WHITE);
        dismissBtn.setBackground(dismissBg);
        dismissBtn.setVisibility(View.GONE);
        dismissBtn.setOnClickListener(v -> {
            Intent i = new Intent(this, FloatingTimerService.class);
            i.setAction(ACTION_DISMISS_ALARM);
            startService(i);
        });
        LinearLayout.LayoutParams dismissLp = new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        );
        dismissLp.setMarginEnd(dp(4));
        pillContainer.addView(dismissBtn, dismissLp);

        // Compact Play / Pause button
        playPauseBtn = new ImageView(this);
        playPauseBtn.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        playPauseBtn.setPadding(dp(6), dp(6), dp(6), dp(6));
        playPauseBtn.setContentDescription("Pause or resume timer");
        playPauseBtn.setOnClickListener(v -> {
            Intent i = new Intent(this, FloatingTimerService.class);
            i.setAction(ACTION_TOGGLE_PAUSE);
            startService(i);
        });
        LinearLayout.LayoutParams ppLp = new LinearLayout.LayoutParams(dp(30), dp(30));
        ppLp.setMarginEnd(dp(4));
        pillContainer.addView(playPauseBtn, ppLp);

        // Compact Close (X) button
        closeBtn = new ImageView(this);
        closeBtn.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        closeBtn.setPadding(dp(6), dp(6), dp(6), dp(6));
        closeBtn.setImageResource(R.drawable.ic_float_close);
        closeBtn.setContentDescription("Close floating timer");
        closeBtn.setOnClickListener(v -> {
            Intent i = new Intent(this, FloatingTimerService.class);
            i.setAction(ACTION_HIDE_OVERLAY);
            startService(i);
        });
        LinearLayout.LayoutParams closeLp = new LinearLayout.LayoutParams(dp(28), dp(28));
        pillContainer.addView(closeBtn, closeLp);

        // Draggable anywhere on pill/time; short tap on pill/time opens the app
        final int touchSlop = ViewConfiguration.get(this).getScaledTouchSlop();
        View.OnTouchListener dragListener = new View.OnTouchListener() {
            private int startX;
            private int startY;
            private float touchX;
            private float touchY;
            private boolean dragged;

            @Override
            public boolean onTouch(View v, MotionEvent event) {
                if (overlayView == null || overlayParams == null) return false;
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
                            int maxX = Math.max(0, dm.widthPixels - overlayView.getWidth());
                            int maxY = Math.max(0, dm.heightPixels - overlayView.getHeight());
                            overlayParams.x = Math.max(0, Math.min(maxX, startX + Math.round(dx)));
                            overlayParams.y = Math.max(0, Math.min(maxY, startY + Math.round(dy)));
                            try {
                                windowManager.updateViewLayout(overlayView, overlayParams);
                            } catch (Exception ignored) {
                            }
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        if (!dragged) {
                            openAppToTimer();
                        }
                        return true;
                    default:
                        return false;
                }
            }
        };

        pillContainer.setOnTouchListener(dragListener);
        timeText.setOnTouchListener(dragListener);

        overlayView = pillContainer;
        try {
            windowManager.addView(overlayView, overlayParams);
            overlayShowing = true;
            lastRenderedMode = "";
        } catch (Exception ignored) {
            overlayView = null;
            overlayShowing = false;
        }
    }

    private void renderOverlay() {
        if (overlayView == null || pillContainer == null) return;

        long elapsed = getCurrentElapsedMs();
        boolean isCountdown = "countdown".equals(sMode);
        boolean isOvertime = isCountdown && elapsed >= sTargetDurationMs && sHasStartedOnce;
        boolean alarmActive = isAlarmActive();

        String stateKey = (alarmActive ? "alarm" : isOvertime ? "ot" : sRunning ? "run" : "pause")
            + ":" + isDark + ":" + accentColor;

        if (!stateKey.equals(lastRenderedMode)) {
            lastRenderedMode = stateKey;

            GradientDrawable bg = new GradientDrawable();
            bg.setCornerRadius(dp(999));

            GradientDrawable dotBg = new GradientDrawable();
            dotBg.setShape(GradientDrawable.OVAL);

            GradientDrawable btnCircle = new GradientDrawable();
            btnCircle.setShape(GradientDrawable.OVAL);

            if (alarmActive) {
                bg.setColor(accentColor);
                bg.setStroke(dp(2), Color.WHITE);
                dotBg.setColor(Color.WHITE);
                timeText.setTextColor(Color.WHITE);
                dismissBtn.setTextColor(accentColor);
                dismissBtn.setVisibility(View.VISIBLE);
                playPauseBtn.setVisibility(View.GONE);
                closeBtn.setColorFilter(Color.WHITE);
            } else {
                int surface = isDark ? Color.parseColor("#171C26") : Color.parseColor("#FFFFFF");
                int stroke = isOvertime
                    ? ALERT_RED
                    : (isDark ? Color.argb(38, 255, 255, 255) : Color.argb(26, 15, 23, 42));
                int ink = isOvertime
                    ? ALERT_RED
                    : (isDark ? Color.parseColor("#F5F7FA") : Color.parseColor("#111315"));
                int muted = isDark ? Color.parseColor("#9BA3B1") : Color.parseColor("#6B7280");
                int circleFill = isDark ? Color.parseColor("#242C3B") : Color.parseColor("#F1F3F7");

                bg.setColor(surface);
                bg.setStroke(dp(isOvertime ? 2 : 1), stroke);
                dotBg.setColor(isOvertime ? ALERT_RED : (sRunning ? accentColor : muted));
                timeText.setTextColor(ink);

                dismissBtn.setVisibility(View.GONE);
                playPauseBtn.setVisibility(View.VISIBLE);
                btnCircle.setColor(circleFill);
                playPauseBtn.setBackground(btnCircle);
                playPauseBtn.setImageResource(sRunning ? R.drawable.ic_float_pause : R.drawable.ic_float_play);
                playPauseBtn.setColorFilter(ink);
                closeBtn.setColorFilter(muted);
            }

            pillContainer.setBackground(bg);
            dotView.setBackground(dotBg);

            if (sRunning || alarmActive) {
                if (dotPulse != null && !dotPulse.isStarted()) {
                    dotPulse.start();
                }
            } else {
                if (dotPulse != null) {
                    dotPulse.cancel();
                }
                dotView.setAlpha(0.65f);
            }
        }

        if (alarmActive) {
            timeText.setText("Time's Up!");
        } else if (isCountdown) {
            if (isOvertime) {
                timeText.setText("+" + formatDuration(elapsed - sTargetDurationMs));
            } else {
                timeText.setText(formatDuration(Math.max(0L, sTargetDurationMs - elapsed)));
            }
        } else {
            timeText.setText(formatDuration(elapsed));
        }
    }

    private void removeOverlay() {
        if (dotPulse != null) {
            dotPulse.cancel();
        }
        if (overlayView != null && windowManager != null) {
            try {
                windowManager.removeView(overlayView);
            } catch (Exception ignored) {
            }
        }
        overlayView = null;
        pillContainer = null;
        overlayShowing = false;
        lastRenderedMode = "";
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
                | Intent.FLAG_ACTIVITY_SINGLE_TOP
                | Intent.FLAG_ACTIVITY_CLEAR_TOP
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
                | Intent.FLAG_ACTIVITY_SINGLE_TOP
                | Intent.FLAG_ACTIVITY_CLEAR_TOP
        );
        launch.putExtra("openTab", "timer");
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        return PendingIntent.getActivity(this, 200, launch, flags);
    }

    private Notification buildOngoingNotification() {
        long elapsed = getCurrentElapsedMs();
        boolean isCountdown = "countdown".equals(sMode);
        boolean isOvertime = isCountdown && elapsed >= sTargetDurationMs && sHasStartedOnce;
        String label = isCountdown ? "Countdown" : "Stopwatch";
        String clockText;
        if (isAlarmActive()) {
            clockText = "Time's Up!";
        } else if (isCountdown) {
            clockText = isOvertime
                ? "+" + formatDuration(elapsed - sTargetDurationMs) + " OT"
                : formatDuration(Math.max(0L, sTargetDurationMs - elapsed));
        } else {
            clockText = formatDuration(elapsed);
        }

        NotificationCompat.Builder builder = new NotificationCompat.Builder(this, CHANNEL_ONGOING_ID)
            .setSmallIcon(R.drawable.ic_float_timer_notif)
            .setContentTitle(label + " · " + clockText)
            .setContentText(sRunning ? "Tap to return to Tally + Timer" : "Paused · Tap to open")
            .setContentIntent(openAppPendingIntent())
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setSilent(true)
            .setColor(accentColor)
            .setPriority(NotificationCompat.PRIORITY_LOW);

        if (isAlarmActive()) {
            builder.addAction(0, "Dismiss", servicePendingIntent(ACTION_DISMISS_ALARM, 11));
        } else {
            builder.addAction(0, sRunning ? "Pause" : "Resume", servicePendingIntent(ACTION_TOGGLE_PAUSE, 12));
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
            .setColor(accentColor)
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

    permissions = [
        "android.permission.VIBRATE",
        "android.permission.SYSTEM_ALERT_WINDOW",
        "android.permission.FOREGROUND_SERVICE",
        "android.permission.FOREGROUND_SERVICE_SPECIAL_USE",
        "android.permission.POST_NOTIFICATIONS",
        "android.permission.WAKE_LOCK",
    ]
    added_perms = []
    for perm in permissions:
        if f'android:name="{perm}"' not in content:
            added_perms.append(f'    <uses-permission android:name="{perm}" />')
    if added_perms:
        content = content.replace("</manifest>", "\n".join(added_perms) + "\n</manifest>", 1)

    if "FloatingTimerService" not in content:
        service_xml = (
            '        <service\n'
            '            android:name=".FloatingTimerService"\n'
            '            android:enabled="true"\n'
            '            android:exported="false"\n'
            '            android:foregroundServiceType="specialUse">\n'
            '            <property\n'
            '                android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"\n'
            '                android:value="Floating timer overlay and background countdown alarm" />\n'
            '        </service>\n'
        )
        content = content.replace("</application>", service_xml + "    </application>", 1)

    manifest_path.write_text(content, encoding="utf-8")
    print("Patched AndroidManifest.xml with overlay, foreground service, notifications, and wake lock")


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
