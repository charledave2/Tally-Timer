"""Patch Capacitor-generated Android project with Tally hardware volume keys and app icons."""

from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ANDROID_RES = ROOT / "android" / "app" / "src" / "main" / "res"
MAIN_JAVA_CANDIDATES = list(
    (ROOT / "android" / "app" / "src" / "main" / "java").rglob("MainActivity.java")
)

MAIN_ACTIVITY_CONTENT = """package com.tallyplustimer.app;

import android.os.Bundle;
import android.view.KeyEvent;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private volatile boolean tallyVolumeActive = true;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (getBridge() != null && getBridge().getWebView() != null) {
            WebView webView = getBridge().getWebView();
            webView.addJavascriptInterface(new VolumeBridge(), "TPTNative");
        }
    }

    public class VolumeBridge {
        @JavascriptInterface
        public void setVolumeMode(boolean enabled) {
            tallyVolumeActive = enabled;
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


if __name__ == "__main__":
    patch_main_activity()
    update_icons()
