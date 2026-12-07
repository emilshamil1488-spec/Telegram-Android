import json
import os
import re
import shutil
import subprocess
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
APP_NAME = "Darknessgram"
PACKAGE_NAME = "org.darknessgram.messenger"

DARKNESS_GLASS_JAVA = """package org.telegram.ui;

import android.graphics.RenderEffect;
import android.graphics.Shader;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.view.View;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.ui.ActionBar.Theme;

public final class DarknessGlass {

    // Матовое графитовое и светлое стекло iOS без неона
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


def rel(path):
    return os.path.join(ROOT, path)


def replace_in_file(path, pattern, repl):
    if not os.path.exists(path):
        print(f"[skip] not found: {path}")
        return
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    new_text = re.sub(pattern, repl, text)
    if new_text != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_text)
        print(f"[ok] patched: {path}")


def rebrand_resources():
    res_dir = rel("TMessagesProj/src/main/res")
    if not os.path.isdir(res_dir):
        return
    for dirpath, _, filenames in os.walk(res_dir):
        if not os.path.basename(dirpath).startswith("values"):
            continue
        for fn in filenames:
            if not fn.endswith(".xml"):
                continue
            p = os.path.join(dirpath, fn)
            replace_in_file(p, r'NovaGram|Novagram|NOVAGRAM', APP_NAME)
            replace_in_file(
                p,
                r'(<string name="AppName(?:Beta)?">)[^<]+(</string>)',
                rf'\1{APP_NAME}\2',
            )


def patch_build_vars():
    app_id = os.environ.get("TG_APP_ID", "").strip()
    app_hash = os.environ.get("TG_APP_HASH", "").strip()
    bv = rel("TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java")
    if app_id:
        replace_in_file(bv, r'public static int APP_ID\s*=\s*\d+;', f'public static int APP_ID = {app_id};')
    if app_hash:
        replace_in_file(bv, r'public static String APP_HASH\s*=\s*"[^"]*";', f'public static String APP_HASH = "{app_hash}";')

    lp = rel("local.properties")
    prefixes = (
        "NOVA_TELEGRAM_API_ID=",
        "NOVA_TELEGRAM_API_HASH=",
        "APP_ID=",
        "APP_HASH=",
        "TELEGRAM_APP_ID=",
        "TELEGRAM_APP_HASH=",
    )
    lines = []
    if os.path.exists(lp):
        with open(lp, "r", encoding="utf-8") as f:
            lines = [l for l in f.readlines() if not l.startswith(prefixes)]
    if app_id and app_hash:
        lines.append(f"NOVA_TELEGRAM_API_ID={app_id}\n")
        lines.append(f"NOVA_TELEGRAM_API_HASH={app_hash}\n")
        lines.append(f"APP_ID={app_id}\n")
        lines.append(f"APP_HASH={app_hash}\n")
        lines.append(f"TELEGRAM_APP_ID={app_id}\n")
        lines.append(f"TELEGRAM_APP_HASH={app_hash}\n")
        with open(lp, "w", encoding="utf-8") as f:
            f.writelines(lines)
        print(f"[ok] updated: {lp}")


def setup_signing():
    ks_path = os.path.abspath(rel("darknessgram.jks")).replace("\\", "/")
    if os.path.exists(ks_path):
        os.remove(ks_path)

    subprocess.run([
        "keytool", "-genkeypair", "-v",
        "-keystore", ks_path,
        "-storetype", "JKS",
        "-keyalg", "RSA",
        "-keysize", "2048",
        "-validity", "10000",
        "-alias", "darkness",
        "-storepass", "android",
        "-keypass", "android",
        "-dname", "CN=Darknessgram, OU=Dev, O=Darknessgram, L=City, S=State, C=US",
    ], check=True)
    print(f"[ok] generated keystore: {ks_path}")

    # Дублируем ключ по пути, который по умолчанию ищет NovaGram
    nova_ks = os.path.abspath(rel("../../keys/brent-novagram-release.jks"))
    os.makedirs(os.path.dirname(nova_ks), exist_ok=True)
    shutil.copyfile(ks_path, nova_ks)

    for gf in [
        rel("TMessagesProj/build.gradle"),
        rel("TMessagesProj_App/build.gradle"),
        rel("TMessagesProj_AppStandalone/build.gradle"),
    ]:
        if not os.path.exists(gf):
            continue
        replace_in_file(gf, r'(?m)^(\s*storeFile\s*=?\s*).+$', rf'\1file("{ks_path}")')
        replace_in_file(gf, r'(?m)^(\s*storePassword\s*=?\s*).+$', r'\1"android"')
        replace_in_file(gf, r'(?m)^(\s*keyAlias\s*=?\s*).+$', r'\1"darkness"')
        replace_in_file(gf, r'(?m)^(\s*keyPassword\s*=?\s*).+$', r'\1"android"')


def patch_package_id():
    for gf in [
        rel("TMessagesProj/build.gradle"),
        rel("TMessagesProj_App/build.gradle"),
        rel("TMessagesProj_AppStandalone/build.gradle"),
    ]:
        replace_in_file(
            gf,
            r'applicationId\s+["\'][^"\']+["\']',
            f'applicationId "{PACKAGE_NAME}"',
        )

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
            }
        ],
        "configuration_version": "1",
    }
    for target in [rel("TMessagesProj/google-services.json"), rel("TMessagesProj_App/google-services.json")]:
        if os.path.isdir(os.path.dirname(target)):
            with open(target, "w", encoding="utf-8") as f:
                json.dump(dummy_gs, f, indent=2)


def inject_ios_glass():
    glass_path = rel("TMessagesProj/src/main/java/org/telegram/ui/DarknessGlass.java")
    os.makedirs(os.path.dirname(glass_path), exist_ok=True)
    with open(glass_path, "w", encoding="utf-8") as f:
        f.write(DARKNESS_GLASS_JAVA)
    print(f"[ok] created: {glass_path}")

    popup_path = rel("TMessagesProj/src/main/java/org/telegram/ui/ActionBar/ActionBarPopupWindow.java")
    replace_in_file(
        popup_path,
        r'(setBackgroundDrawable\(backgroundDrawable\);)',
        r'\1\n        if (getContentView() != null) { org.telegram.ui.DarknessGlass.applySurface(getContentView(), 18f, false); }',
    )

    enter_path = rel("TMessagesProj/src/main/java/org/telegram/ui/Components/ChatActivityEnterView.java")
    replace_in_file(
        enter_path,
        r'(messageEditText\s*=\s*new\s+EditField\([^;]+;)',
        r'\1\n        org.telegram.ui.DarknessGlass.applySurface(this, 22f, false);',
    )

    theme_path = rel("TMessagesProj/src/main/java/org/telegram/ui/ActionBar/Theme.java")
    replace_in_file(
        theme_path,
        r'(defaultColors\.put\(key_actionBarDefault,\s*)0x[0-9A-Fa-f]+(\);)',
        r'\g<1>0xB8141416\2',
    )
    replace_in_file(
        theme_path,
        r'(defaultColors\.put\(key_chat_messagePanelBackground,\s*)0x[0-9A-Fa-f]+(\);)',
        r'\g<1>0xB8141416\2',
    )


if __name__ == "__main__":
    rebrand_resources()
    patch_build_vars()
    setup_signing()
    patch_package_id()
    inject_ios_glass()
    print("Darknessgram (NovaGram base + iOS Glass) patch complete.")
