"""Patch Capacitor-generated Android project with volume keys, adaptive status bar, native haptics, and icons."""

from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ANDROID_MAIN = ROOT / "android" / "app" / "src" / "main"
ANDROID_RES = ANDROID_MAIN / "res"
MAIN_JAVA_CANDIDATES = list((ANDROID_MAIN / "java").rglob("MainActivity.java"))

MAIN_ACTIVITY_CONTENT = """package com.tallyplustimer.app;

import android.content.Context;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.view.KeyEvent;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private static final int LIGHT_BG = Color.parseColor("#F8F9FB");
    private static final int DARK_BG = Color.parseColor("#0D1016");

    private volatile boolean tallyVolumeActive = true;
    private volatile boolean currentIsDark = false;
    private volatile int currentBgColor = LIGHT_BG;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        applySystemBars(currentIsDark, currentBgColor);
        if (getBridge() != null && getBridge().getWebView() != null) {
            WebView webView = getBridge().getWebView();
            webView.addJavascriptInterface(new TPTBridge(), "TPTNative");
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


def patch_main_activity() -> None:
    if not MAIN_JAVA_CANDIDATES:
        raise FileNotFoundError("Could not locate MainActivity.java under android/app/src/main/java")
    target = MAIN_JAVA_CANDIDATES[0]
    target.write_text(MAIN_ACTIVITY_CONTENT, encoding="utf-8")
    print(f"Patched {target}")


def patch_manifest() -> None:
    manifest_path = ANDROID_MAIN / "AndroidManifest.xml"
    if not manifest_path.exists():
        print("AndroidManifest.xml not found, skipping VIBRATE permission patch")
        return
    content = manifest_path.read_text(encoding="utf-8")
    perm = '<uses-permission android:name="android.permission.VIBRATE" />'
    if "android.permission.VIBRATE" not in content:
        content = content.replace("</manifest>", f"    {perm}\n</manifest>", 1)
        manifest_path.write_text(content, encoding="utf-8")
        print("Added VIBRATE permission to AndroidManifest.xml")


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
    patch_manifest()
    patch_styles()
    patch_strings()
    update_icons()
    update_splash_assets()
