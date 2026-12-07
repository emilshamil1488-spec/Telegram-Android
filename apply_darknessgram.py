import json
import os
import re

APP_NAME = "Darknessgram"
PACKAGE_NAME = "org.darknessgram.messenger"

DARKNESS_GLASS_JAVA = """package org.telegram.ui;

import android.graphics.Color;
import android.graphics.RenderEffect;
import android.graphics.Shader;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.view.View;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.ui.ActionBar.Theme;

public final class DarknessGlass {

    public static final int DARK_GLASS_BG = 0xB8141416;
    public static final int DARK_GLASS_STROKE = 0x24FFFFFF;
    public static final int LIGHT_GLASS_BG = 0xCCF2F2F7;
    public static final int LIGHT_GLASS_STROKE = 0x55FFFFFF;

    private DarknessGlass() {}

    public static GradientDrawable createGlassDrawable(boolean isDark, float radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setShape(GradientDrawable.RECTANGLE);
        d.setCornerRadius(AndroidUtilities.dp(radiusDp));
        d.setColor(isDark ? DARK_GLASS_BG : LIGHT_GLASS_BG);
        d.setStroke(
            Math.max(1, AndroidUtilities.dp(0.8f)),
            isDark ? DARK_GLASS_STROKE : LIGHT_GLASS_STROKE
        );
        return d;
    }

    public static void applySurface(View view, float radiusDp, boolean enableBlur) {
        if (view == null) return;
        boolean isDark = Theme.isCurrentThemeDark();
        view.setBackground(createGlassDrawable(isDark, radiusDp));
        view.setClipToOutline(true);
        if (enableBlur && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            view.setRenderEffect(
                RenderEffect.createBlurEffect(28f, 28f, Shader.TileMode.CLAMP)
            );
        }
    }
}
"""


def replace_in_file(path, pattern, repl):
    if not os.path.exists(path):
        print(f"[skip] not found: {path}")
        return
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    new_text = re.sub(pattern, repl, text)
    if new_text != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_text)
        print(f"[ok] patched: {path}")


def patch_strings():
    res_dir = "TMessagesProj/src/main/res"
    if not os.path.isdir(res_dir):
        return
    for entry in os.listdir(res_dir):
        if not entry.startswith("values"):
            continue
        strings_xml = os.path.join(res_dir, entry, "strings.xml")
        if os.path.exists(strings_xml):
            replace_in_file(
                strings_xml,
                r'(<string name="AppName(?:Beta)?">)[^<]+(</string>)',
                rf'\1{APP_NAME}\2',
            )


def patch_build_vars():
    app_id = os.environ.get("TG_APP_ID", "").strip()
    app_hash = os.environ.get("TG_APP_HASH", "").strip()
    bv_path = "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java"
    if app_id:
        replace_in_file(
            bv_path,
            r'public static int APP_ID\s*=\s*\d+;',
            f'public static int APP_ID = {app_id};',
        )
    if app_hash:
        replace_in_file(
            bv_path,
            r'public static String APP_HASH\s*=\s*"[^"]*";',
            f'public static String APP_HASH = "{app_hash}";',
        )


def patch_package_and_firebase():
    gradle_files = [
        "TMessagesProj/build.gradle",
        "TMessagesProj_App/build.gradle",
        "TMessagesProj_AppStandalone/build.gradle",
    ]
    for gf in gradle_files:
        replace_in_file(
            gf,
            r'applicationId\s+"org\.telegram\.messenger(?:\.web|\.beta)?"',
            f'applicationId "{PACKAGE_NAME}"',
        )

    # Заглушка google-services.json, чтобы сборка не падала на Firebase
    dummy_gs = {
        "project_info": {
            "project_number": "100000000000",
            "project_id": "darknessgram-build",
            "storage_bucket": "darknessgram-build.appspot.com",
        },
        "client": [
            {
                "client_info": {
                    "mobilesdk_app_id": "1:100000000000:android:0000000000000000",
                    "android_client_info": {"package_name": PACKAGE_NAME},
                },
                "api_key": [{"current_key": "AIzaSyDarknessgramPlaceholderKey000000"}],
            },
            {
                "client_info": {
                    "mobilesdk_app_id": "1:100000000000:android:0000000000000001",
                    "android_client_info": {"package_name": f"{PACKAGE_NAME}.beta"},
                },
                "api_key": [{"current_key": "AIzaSyDarknessgramPlaceholderKey000000"}],
            },
        ],
        "configuration_version": "1",
    }
    for target in [
        "TMessagesProj/google-services.json",
        "TMessagesProj_App/google-services.json",
    ]:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            json.dump(dummy_gs, f, indent=2)
        print(f"[ok] wrote: {target}")


def inject_glass_ui():
    glass_path = "TMessagesProj/src/main/java/org/telegram/ui/DarknessGlass.java"
    os.makedirs(os.path.dirname(glass_path), exist_ok=True)
    with open(glass_path, "w", encoding="utf-8") as f:
        f.write(DARKNESS_GLASS_JAVA)
    print(f"[ok] created: {glass_path}")

    # Скруглённые матовые всплывающие окна в стиле iOS
    popup_path = "TMessagesProj/src/main/java/org/telegram/ui/ActionBar/ActionBarPopupWindow.java"
    replace_in_file(
        popup_path,
        r'(setBackgroundDrawable\(backgroundDrawable\);)',
        r'\1\n        if (getContentView() != null) { org.telegram.ui.DarknessGlass.applySurface(getContentView(), 18f, false); }',
    )

    # Приглушённые монохромные акценты в ночной теме (без неона)
    theme_path = "TMessagesProj/src/main/java/org/telegram/ui/ActionBar/Theme.java"
    replace_in_file(
        theme_path,
        r'(defaultColors\.put\(key_actionBarDefault,\s*)0x[0-9A-Fa-f]+(\);)',
        r'\g<1>0xB8141416\2',
    )


if __name__ == "__main__":
    patch_strings()
    patch_build_vars()
    patch_package_and_firebase()
    inject_glass_ui()
    print("Darknessgram patch applied.")
