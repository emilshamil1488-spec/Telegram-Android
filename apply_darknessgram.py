import json
import os
import re
import shutil
import subprocess
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
APP_NAME = "Darknessgram"
PACKAGE_NAME = "org.darknessgram.messenger"

DARKNESS_CONFIG_JAVA = """package org.telegram.messenger;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.text.TextUtils;

import org.telegram.tgnet.TLRPC;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

public final class DarknessConfig {

    private static final String PREFS_NAME = "darknessgram_config_v1";
    private static final String KEY_GHOST_ENABLED = "ghost_enabled";
    private static final String KEY_DONT_READ = "ghost_dont_read";
    private static final String KEY_DONT_TYPING = "ghost_dont_typing";
    private static final String KEY_DONT_ONLINE = "ghost_dont_online";
    private static final String KEY_READ_ON_SEND = "ghost_read_on_send";
    private static final String KEY_KEEP_DELETED = "keep_deleted_messages";
    private static final String KEY_IOS_GLASS = "ios_glass_enabled";
    private static final String KEY_SMOOTH_SCROLL = "smooth_inertial_scroll";
    private static final String KEY_DELETED_IDS = "deleted_msg_keys";

    private static final Set<String> deletedKeysCache = Collections.synchronizedSet(new HashSet<>());
    private static boolean cacheLoaded = false;
    private static volatile long allowReadUntilMs = 0L;

    private DarknessConfig() {}

    private static SharedPreferences prefs() {
        Context ctx = ApplicationLoader.applicationContext;
        if (ctx == null) return null;
        return ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
    }

    private static synchronized void ensureDeletedCache() {
        if (cacheLoaded) return;
        SharedPreferences p = prefs();
        if (p != null) {
            Set<String> saved = p.getStringSet(KEY_DELETED_IDS, null);
            if (saved != null) {
                deletedKeysCache.addAll(saved);
            }
            cacheLoaded = true;
        }
    }

    private static void saveDeletedCache() {
        SharedPreferences p = prefs();
        if (p != null) {
            synchronized (deletedKeysCache) {
                p.edit().putStringSet(KEY_DELETED_IDS, new HashSet<>(deletedKeysCache)).apply();
            }
        }
    }

    public static boolean isGhostModeEnabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_GHOST_ENABLED, true);
    }

    public static void setGhostModeEnabled(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_GHOST_ENABLED, v).apply();
    }

    public static boolean isDontReadEnabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_DONT_READ, true);
    }

    public static void setDontReadEnabled(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_DONT_READ, v).apply();
    }

    public static boolean isDontTypingEnabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_DONT_TYPING, true);
    }

    public static void setDontTypingEnabled(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_DONT_TYPING, v).apply();
    }

    public static boolean isDontOnlineEnabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_DONT_ONLINE, true);
    }

    public static void setDontOnlineEnabled(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_DONT_ONLINE, v).apply();
    }

    public static boolean isReadOnSendEnabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_READ_ON_SEND, true);
    }

    public static void setReadOnSendEnabled(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_READ_ON_SEND, v).apply();
    }

    public static boolean shouldKeepDeletedMessages() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_KEEP_DELETED, true);
    }

    public static void setKeepDeletedMessages(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_KEEP_DELETED, v).apply();
    }

    public static boolean isIosGlassEnabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_IOS_GLASS, true);
    }

    public static void setIosGlassEnabled(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_IOS_GLASS, v).apply();
    }

    public static boolean isSmoothScrollEnabled() {
        SharedPreferences p = prefs();
        return p == null || p.getBoolean(KEY_SMOOTH_SCROLL, true);
    }

    public static void setSmoothScrollEnabled(boolean v) {
        SharedPreferences p = prefs();
        if (p != null) p.edit().putBoolean(KEY_SMOOTH_SCROLL, v).apply();
    }

    public static void onUserSentMessage() {
        if (isReadOnSendEnabled()) {
            allowReadUntilMs = SystemClock.elapsedRealtime() + 2000L;
        }
    }

    public static boolean shouldBlockRequest(Object object) {
        if (object == null) return false;

        if (object instanceof TLRPC.TL_messages_sendMessage
                || object instanceof TLRPC.TL_messages_sendMedia
                || object instanceof TLRPC.TL_messages_sendMultiMedia) {
            onUserSentMessage();
            return false;
        }

        if (!isGhostModeEnabled()) {
            return false;
        }

        if (isDontOnlineEnabled() && object instanceof TLRPC.TL_account_updateStatus) {
            ((TLRPC.TL_account_updateStatus) object).offline = true;
            return false;
        }

        if (isDontTypingEnabled() && (object instanceof TLRPC.TL_messages_setTyping
                || object instanceof TLRPC.TL_messages_setEncryptedTyping)) {
            return true;
        }

        if (isDontReadEnabled() && (object instanceof TLRPC.TL_messages_readHistory
                || object instanceof TLRPC.TL_channels_readHistory
                || object instanceof TLRPC.TL_messages_readEncryptedHistory
                || object instanceof TLRPC.TL_messages_readMessageContents)) {
            return SystemClock.elapsedRealtime() > allowReadUntilMs;
        }

        return false;
    }

    public static void markMessagesDeleted(long dialogId, ArrayList<Integer> messages) {
        if (messages == null || messages.isEmpty()) return;
        ensureDeletedCache();
        boolean changed = false;
        for (int i = 0; i < messages.size(); i++) {
            Integer id = messages.get(i);
            if (id != null) {
                if (deletedKeysCache.add(dialogId + "_" + id)) {
                    changed = true;
                }
            }
        }
        if (changed) {
            saveDeletedCache();
        }
    }

    public static boolean isMessageDeleted(long dialogId, int messageId) {
        if (!shouldKeepDeletedMessages()) return false;
        ensureDeletedCache();
        return deletedKeysCache.contains(dialogId + "_" + messageId);
    }

    public static String decorateTimeString(CharSequence rawTime, long dialogId, int messageId) {
        String base = rawTime == null ? "" : rawTime.toString();
        if (isMessageDeleted(dialogId, messageId) && !base.contains("удалено")) {
            return TextUtils.isEmpty(base) ? "🗑 удалено" : "🗑 удалено · " + base;
        }
        return base;
    }
}
"""

DARKNESS_GLASS_JAVA = """package org.telegram.ui;

import android.graphics.RenderEffect;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.os.Build;
import android.view.View;
import android.view.animation.OvershootInterpolator;
import android.view.animation.PathInterpolator;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.DarknessConfig;
import org.telegram.ui.ActionBar.Theme;

public final class DarknessGlass {

    // Монохромная палитра матового стекла iOS Glass без неона
    public static final int DARK_GLASS_TOP = 0xCC1C1C20;
    public static final int DARK_GLASS_BOTTOM = 0xB8111114;
    public static final int DARK_GLASS_STROKE = 0x2EFFFFFF;
    public static final int DARK_GLASS_INNER_GLOW = 0x18FFFFFF;

    public static final int LIGHT_GLASS_TOP = 0xDCF8F8FB;
    public static final int LIGHT_GLASS_BOTTOM = 0xC8ECECF2;
    public static final int LIGHT_GLASS_STROKE = 0x66FFFFFF;
    public static final int LIGHT_GLASS_INNER_GLOW = 0x44FFFFFF;

    public static final PathInterpolator IOS_EASE = new PathInterpolator(0.22f, 1.0f, 0.36f, 1.0f);

    private DarknessGlass() {}

    public static Drawable createGlassDrawable(boolean isDark, float radiusDp) {
        float r = AndroidUtilities.dp(radiusDp);
        int strokePx = Math.max(1, AndroidUtilities.dp(0.8f));

        GradientDrawable base = new GradientDrawable(
            GradientDrawable.Orientation.TOP_BOTTOM,
            isDark ? new int[]{DARK_GLASS_TOP, DARK_GLASS_BOTTOM}
                   : new int[]{LIGHT_GLASS_TOP, LIGHT_GLASS_BOTTOM}
        );
        base.setShape(GradientDrawable.RECTANGLE);
        base.setCornerRadius(r);
        base.setStroke(strokePx, isDark ? DARK_GLASS_STROKE : LIGHT_GLASS_STROKE);

        GradientDrawable sheen = new GradientDrawable(
            GradientDrawable.Orientation.TOP_BOTTOM,
            isDark ? new int[]{DARK_GLASS_INNER_GLOW, 0x00FFFFFF}
                   : new int[]{LIGHT_GLASS_INNER_GLOW, 0x00FFFFFF}
        );
        sheen.setShape(GradientDrawable.RECTANGLE);
        sheen.setCornerRadius(r);

        LayerDrawable layer = new LayerDrawable(new Drawable[]{base, sheen});
        layer.setLayerInset(1, strokePx, strokePx, strokePx, strokePx);
        return layer;
    }

    public static void applySurface(View view, float radiusDp, boolean enableBlur) {
        if (view == null || !DarknessConfig.isIosGlassEnabled()) return;
        boolean isDark = Theme.isCurrentThemeDark();
        view.setBackground(createGlassDrawable(isDark, radiusDp));
        view.setClipToOutline(true);
        if (enableBlur && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            view.setRenderEffect(
                RenderEffect.createBlurEffect(30f, 30f, Shader.TileMode.CLAMP)
            );
        }
    }

    public static void animatePopupAppear(View view) {
        if (view == null) return;
        view.setAlpha(0f);
        view.setScaleX(0.93f);
        view.setScaleY(0.93f);
        view.animate()
            .alpha(1f)
            .scaleX(1f)
            .scaleY(1f)
            .setDuration(210L)
            .setInterpolator(new OvershootInterpolator(1.05f))
            .start();
    }
}
"""

DARKNESS_SCROLL_PHYSICS_JAVA = """package org.telegram.ui;

import android.view.View;
import android.view.animation.PathInterpolator;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.RecyclerView;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.DarknessConfig;

public final class DarknessScrollPhysics {

    private static final PathInterpolator INERTIAL_CURVE = new PathInterpolator(0.19f, 1.0f, 0.22f, 1.0f);

    private DarknessScrollPhysics() {}

    public static void attach(final RecyclerView rv) {
        if (rv == null) return;
        rv.setOverScrollMode(View.OVER_SCROLL_ALWAYS);

        rv.addOnScrollListener(new RecyclerView.OnScrollListener() {
            private float smoothedDy = 0f;

            @Override
            public void onScrollStateChanged(@NonNull RecyclerView recyclerView, int newState) {
                if (newState == RecyclerView.SCROLL_STATE_IDLE) {
                    smoothedDy = 0f;
                    int count = recyclerView.getChildCount();
                    for (int i = 0; i < count; i++) {
                        View child = recyclerView.getChildAt(i);
                        if (child != null && (child.getTranslationY() != 0f || child.getScaleX() != 1f)) {
                            child.animate()
                                .translationY(0f)
                                .scaleX(1f)
                                .scaleY(1f)
                                .alpha(1f)
                                .setDuration(240L)
                                .setInterpolator(INERTIAL_CURVE)
                                .start();
                        }
                    }
                }
            }

            @Override
            public void onScrolled(@NonNull RecyclerView recyclerView, int dx, int dy) {
                if (!DarknessConfig.isSmoothScrollEnabled() || dy == 0) return;

                // Мягкое инерционное сглаживание скорости
                smoothedDy = smoothedDy * 0.72f + dy * 0.28f;
                float maxShift = AndroidUtilities.dp(10f);
                float shift = Math.max(-maxShift, Math.min(maxShift, smoothedDy * 0.14f));
                float scale = 1f - Math.min(0.015f, Math.abs(smoothedDy) * 0.00018f);

                int count = recyclerView.getChildCount();
                for (int i = 0; i < count; i++) {
                    View child = recyclerView.getChildAt(i);
                    if (child == null) continue;
                    float edgeFactor = (count <= 1) ? 0.5f : (float) i / (float) (count - 1);
                    float directionalFactor = dy > 0 ? (0.35f + 0.65f * edgeFactor) : (1.0f - 0.65f * edgeFactor);
                    child.setTranslationY(shift * directionalFactor);
                    child.setScaleX(scale);
                    child.setScaleY(scale);
                }
            }
        });
    }
}
"""

DARKNESS_SETTINGS_ACTIVITY_JAVA = """package org.telegram.ui;

import android.content.Context;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;

import org.telegram.messenger.DarknessConfig;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.HeaderCell;
import org.telegram.ui.Cells.ShadowSectionCell;
import org.telegram.ui.Cells.TextCheckCell;
import org.telegram.ui.Cells.TextInfoPrivacyCell;
import org.telegram.ui.Components.LayoutHelper;
import org.telegram.ui.Components.RecyclerListView;

public class DarknessSettingsActivity extends BaseFragment {

    private RecyclerListView listView;
    private ListAdapter listAdapter;

    private int rowCount;
    private int ghostHeaderRow;
    private int ghostEnabledRow;
    private int ghostDontReadRow;
    private int ghostDontTypingRow;
    private int ghostDontOnlineRow;
    private int ghostReadOnSendRow;
    private int ghostDividerRow;

    private int deletedHeaderRow;
    private int keepDeletedRow;
    private int deletedInfoRow;

    private int uiHeaderRow;
    private int iosGlassRow;
    private int smoothScrollRow;
    private int footerInfoRow;

    @Override
    public boolean onFragmentCreate() {
        updateRows();
        return super.onFragmentCreate();
    }

    private void updateRows() {
        rowCount = 0;
        ghostHeaderRow = rowCount++;
        ghostEnabledRow = rowCount++;
        ghostDontReadRow = rowCount++;
        ghostDontTypingRow = rowCount++;
        ghostDontOnlineRow = rowCount++;
        ghostReadOnSendRow = rowCount++;
        ghostDividerRow = rowCount++;

        deletedHeaderRow = rowCount++;
        keepDeletedRow = rowCount++;
        deletedInfoRow = rowCount++;

        uiHeaderRow = rowCount++;
        iosGlassRow = rowCount++;
        smoothScrollRow = rowCount++;
        footerInfoRow = rowCount++;
    }

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setAllowOverlayTitle(true);
        actionBar.setTitle("Настройки Darknessgram");
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) {
                    finishFragment();
                }
            }
        });

        FrameLayout frameLayout = new FrameLayout(context);
        frameLayout.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));
        fragmentView = frameLayout;

        listView = new RecyclerListView(context);
        listView.setLayoutManager(new LinearLayoutManager(context, LinearLayoutManager.VERTICAL, false));
        listView.setVerticalScrollBarEnabled(false);
        listAdapter = new ListAdapter(context);
        listView.setAdapter(listAdapter);
        frameLayout.addView(listView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.MATCH_PARENT));

        listView.setOnItemClickListener((view, position) -> {
            if (!(view instanceof TextCheckCell)) return;
            TextCheckCell cell = (TextCheckCell) view;
            if (position == ghostEnabledRow) {
                boolean next = !DarknessConfig.isGhostModeEnabled();
                DarknessConfig.setGhostModeEnabled(next);
                cell.setChecked(next);
            } else if (position == ghostDontReadRow) {
                boolean next = !DarknessConfig.isDontReadEnabled();
                DarknessConfig.setDontReadEnabled(next);
                cell.setChecked(next);
            } else if (position == ghostDontTypingRow) {
                boolean next = !DarknessConfig.isDontTypingEnabled();
                DarknessConfig.setDontTypingEnabled(next);
                cell.setChecked(next);
            } else if (position == ghostDontOnlineRow) {
                boolean next = !DarknessConfig.isDontOnlineEnabled();
                DarknessConfig.setDontOnlineEnabled(next);
                cell.setChecked(next);
            } else if (position == ghostReadOnSendRow) {
                boolean next = !DarknessConfig.isReadOnSendEnabled();
                DarknessConfig.setReadOnSendEnabled(next);
                cell.setChecked(next);
            } else if (position == keepDeletedRow) {
                boolean next = !DarknessConfig.shouldKeepDeletedMessages();
                DarknessConfig.setKeepDeletedMessages(next);
                cell.setChecked(next);
            } else if (position == iosGlassRow) {
                boolean next = !DarknessConfig.isIosGlassEnabled();
                DarknessConfig.setIosGlassEnabled(next);
                cell.setChecked(next);
            } else if (position == smoothScrollRow) {
                boolean next = !DarknessConfig.isSmoothScrollEnabled();
                DarknessConfig.setSmoothScrollEnabled(next);
                cell.setChecked(next);
            }
        });

        return fragmentView;
    }

    private class ListAdapter extends RecyclerListView.SelectionAdapter {
        private final Context mContext;

        public ListAdapter(Context context) {
            mContext = context;
        }

        @Override
        public boolean isEnabled(RecyclerView.ViewHolder holder) {
            return holder.getItemViewType() == 1;
        }

        @Override
        public int getItemCount() {
            return rowCount;
        }

        @NonNull
        @Override
        public RecyclerView.ViewHolder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
            View view;
            if (viewType == 0) {
                view = new HeaderCell(mContext);
                view.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
            } else if (viewType == 1) {
                view = new TextCheckCell(mContext);
                view.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
            } else if (viewType == 2) {
                view = new TextInfoPrivacyCell(mContext);
            } else {
                view = new ShadowSectionCell(mContext);
            }
            return new RecyclerListView.Holder(view);
        }

        @Override
        public void onBindViewHolder(@NonNull RecyclerView.ViewHolder holder, int position) {
            int type = holder.getItemViewType();
            if (type == 0) {
                HeaderCell header = (HeaderCell) holder.itemView;
                if (position == ghostHeaderRow) {
                    header.setText("Режим призрака");
                } else if (position == deletedHeaderRow) {
                    header.setText("Удалённые сообщения");
                } else if (position == uiHeaderRow) {
                    header.setText("Стекло iOS Glass и анимации");
                }
            } else if (type == 1) {
                TextCheckCell check = (TextCheckCell) holder.itemView;
                if (position == ghostEnabledRow) {
                    check.setTextAndCheck("Включить режим призрака", DarknessConfig.isGhostModeEnabled(), true);
                } else if (position == ghostDontReadRow) {
                    check.setTextAndCheck("Не читать сообщения (скрыть галочки)", DarknessConfig.isDontReadEnabled(), true);
                } else if (position == ghostDontTypingRow) {
                    check.setTextAndCheck("Скрывать статус «печатает...»", DarknessConfig.isDontTypingEnabled(), true);
                } else if (position == ghostDontOnlineRow) {
                    check.setTextAndCheck("Скрывать статус «в сети»", DarknessConfig.isDontOnlineEnabled(), true);
                } else if (position == ghostReadOnSendRow) {
                    check.setTextAndCheck("Читать чат при отправке ответа", DarknessConfig.isReadOnSendEnabled(), false);
                } else if (position == keepDeletedRow) {
                    check.setTextAndCheck("Сохранять удалённые сообщения в чате", DarknessConfig.shouldKeepDeletedMessages(), false);
                } else if (position == iosGlassRow) {
                    check.setTextAndCheck("Матовый интерфейс iOS Glass", DarknessConfig.isIosGlassEnabled(), true);
                } else if (position == smoothScrollRow) {
                    check.setTextAndCheck("Smooth Inertial Scrolling (плавный скролл)", DarknessConfig.isSmoothScrollEnabled(), false);
                }
            } else if (type == 2) {
                TextInfoPrivacyCell info = (TextInfoPrivacyCell) holder.itemView;
                if (position == deletedInfoRow) {
                    info.setText("Когда собеседник удаляет сообщение, оно остаётся в переписке с пометкой «🗑 удалено».");
                } else if (position == footerInfoRow) {
                    info.setText("Darknessgram для Android · iOS Glass Edition");
                }
            }
        }

        @Override
        public int getItemViewType(int position) {
            if (position == ghostHeaderRow || position == deletedHeaderRow || position == uiHeaderRow) {
                return 0;
            }
            if (position == deletedInfoRow || position == footerInfoRow) {
                return 2;
            }
            if (position == ghostDividerRow) {
                return 3;
            }
            return 1;
        }
    }
}
"""

RU_TRANSLATIONS = {
    "ghost": "Режим призрака",
    "privacy": "Приватность и защита",
    "security": "Безопасность",
    "appearance": "Внешний вид",
    "chat": "Настройки чатов",
    "chats": "Чаты",
    "general": "Основные настройки",
    "media": "Медиа и загрузка",
    "network": "Сеть и прокси",
    "calls": "Звонки",
    "hide ip": "Скрывать IP-адрес в звонках",
    "peer-to-peer": "P2P только с контактами",
    "screenshot": "Запретить скриншоты",
    "exif": "Очищать EXIF-метаданные фото",
    "metadata": "Удалять метаданные файлов",
    "auto-delete": "Автоудаление сообщений",
    "auto delete": "Автоудаление сообщений",
    "emergency": "Экстренный PIN-код",
    "decoy": "Режим маскировки (ложный аккаунт)",
    "passcode": "Код-пароль",
    "pin": "PIN-код",
    "wipe": "Очистка данных",
    "relay": "Релей-сервер",
    "dns": "Защищённый DNS (DoH)",
    "deleted": "Удалённые сообщения",
    "anti-delete": "Антиудаление сообщений",
    "typing": "Скрывать статус «печатает»",
    "online": "Скрывать статус «в сети»",
    "read": "Не отмечать прочитанным",
    "forward": "Пересылка без автора",
    "copy": "Копировать без ограничений",
    "confirm": "Подтверждение отправки",
    "sticker": "Подтверждать отправку стикеров",
    "gif": "Подтверждать отправку GIF",
    "voice": "Подтверждать отправку голосовых",
    "video": "Подтверждать отправку видеосообщений",
    "round": "Подтверждать отправку кружков",
    "drawer": "Боковое меню",
    "folder": "Папки чатов",
    "tabs": "Вкладки чатов",
    "blur": "Размытие фона",
    "glass": "Стеклянный интерфейс iOS Glass",
    "animation": "Плавные анимации",
    "scroll": "Плавный инерционный скроллинг",
    "about": "О приложении Darknessgram",
    "source": "Darknessgram Edition",
    "github": "Darknessgram",
}


def rel(path):
    return os.path.join(ROOT, path)


def replace_in_file(path, pattern, repl):
    if not os.path.exists(path):
        print(f"[skip] not found: {path}")
        return False
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    new_text = re.sub(pattern, repl, text)
    if new_text != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_text)
        print(f"[ok] patched: {path}")
        return True
    return False


def translate_english_to_ru(text):
    clean = re.sub(r'NovaGram|Novagram|NOVAGRAM|Nova Gram', APP_NAME, text)
    lower = clean.lower()
    if any("а" <= ch.lower() <= "я" for ch in clean):
        return clean
    for eng_key, ru_val in RU_TRANSLATIONS.items():
        if eng_key in lower:
            return ru_val
    return clean


def rebrand_and_localize_resources():
    res_dir = rel("TMessagesProj/src/main/res")
    if not os.path.isdir(res_dir):
        return

    for dirpath, _, filenames in os.walk(res_dir):
        folder = os.path.basename(dirpath)
        if not folder.startswith("values"):
            continue
        for fn in filenames:
            if not fn.endswith(".xml"):
                continue
            p = os.path.join(dirpath, fn)
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            updated = re.sub(r'NovaGram|Novagram|NOVAGRAM|Nova Gram|НоваГрам|Новаграм|новаграм', APP_NAME, content)
            updated = re.sub(r'https?://github\.com/confeden[^\s"<]*', '', updated)
            updated = re.sub(r'https?://t\.me/novagram[^\s"<]*', '', updated)
            updated = re.sub(r'(<string name="AppName(?:Beta)?">)[^<]+(</string>)', rf'\1{APP_NAME}\2', updated)

            # Переводим все модовые строки (novagram_*.xml и строки с упоминанием Darknessgram) на русский
            if "novagram" in fn.lower() or folder == "values-ru":
                def _loc_match(m):
                    prefix, inner, suffix = m.group(1), m.group(2), m.group(3)
                    return prefix + translate_english_to_ru(inner) + suffix

                updated = re.sub(r'(<string\b[^>]*>)([^<]+)(</string>)', _loc_match, updated)

            if updated != content:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(updated)
                print(f"[ok] localized & rebranded: {p}")


def scrub_novagram_and_github_in_code():
    src_dir = rel("TMessagesProj/src/main/java")
    if not os.path.isdir(src_dir):
        return

    for dirpath, _, filenames in os.walk(src_dir):
        for fn in filenames:
            if not fn.endswith((".java", ".kt")):
                continue
            p = os.path.join(dirpath, fn)
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()

            orig = text
            # Удаляем ссылки на GitHub NovaGram в коде и блокируем их открытие
            text = re.sub(r'https?://github\.com/confeden[^\s"\']*', '', text)
            text = re.sub(r'https?://t\.me/novagram[^\s"\']*', '', text)
            # Заменяем NovaGram только внутри строковых литералов "...", не ломая имена классов/пакетов
            text = re.sub(
                r'"([^"\n]*?)(?:NovaGram|Novagram|NOVAGRAM|Nova Gram|НоваГрам|Новаграм)([^"\n]*?)"',
                rf'"\1{APP_NAME}\2"',
                text,
            )
            # Если в настройках есть клик по пустой ссылке (после удаления GitHub) — не открываем браузер
            text = re.sub(
                r'Browser\.openUrl\(([^,]+),\s*""\s*\);',
                r'/* github link removed */',
                text,
            )

            if text != orig:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(text)
                print(f"[ok] scrubbed mentions/links in: {p}")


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


def write_java_file(rel_path, code):
    full = rel(rel_path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(code)
    print(f"[ok] created: {full}")


def inject_features():
    write_java_file("TMessagesProj/src/main/java/org/telegram/messenger/DarknessConfig.java", DARKNESS_CONFIG_JAVA)
    write_java_file("TMessagesProj/src/main/java/org/telegram/ui/DarknessGlass.java", DARKNESS_GLASS_JAVA)
    write_java_file("TMessagesProj/src/main/java/org/telegram/ui/DarknessScrollPhysics.java", DARKNESS_SCROLL_PHYSICS_JAVA)
    write_java_file("TMessagesProj/src/main/java/org/telegram/ui/DarknessSettingsActivity.java", DARKNESS_SETTINGS_ACTIVITY_JAVA)

    # 1. Режим призрака: перехват MTProto запросов (чтение, набор текста, онлайн)
    conn_path = rel("TMessagesProj/src/main/java/org/telegram/tgnet/ConnectionsManager.java")
    replace_in_file(
        conn_path,
        r'(public\s+void\s+sendRequestInternal\s*\([^)]*\)\s*\{)',
        r'\1\n        if (org.telegram.messenger.DarknessConfig.shouldBlockRequest(object)) { return; }',
    )

    # 2. Антиудаление: не стираем удалённые сообщения из локальной БД
    storage_path = rel("TMessagesProj/src/main/java/org/telegram/messenger/MessagesStorage.java")
    replace_in_file(
        storage_path,
        r'(public\s+void\s+markMessagesAsDeleted\s*\(\s*(?:final\s+)?long\s+(\w+)\s*,\s*(?:final\s+)?ArrayList<Integer>\s+(\w+)[^)]*\)\s*\{)',
        r'\1\n        if (org.telegram.messenger.DarknessConfig.shouldKeepDeletedMessages() && \3 != null && !\3.isEmpty()) { org.telegram.messenger.DarknessConfig.markMessagesDeleted(\2, \3); return; }',
    )

    # 3. Антиудаление: оставляем пузыри в открытом чате и обновляем вид
    chat_act_path = rel("TMessagesProj/src/main/java/org/telegram/ui/ChatActivity.java")
    replace_in_file(
        chat_act_path,
        r'(if\s*\(\s*id\s*==\s*NotificationCenter\.messagesDeleted\s*\)\s*\{)',
        r'\1\n            if (org.telegram.messenger.DarknessConfig.shouldKeepDeletedMessages()) { if (chatAdapter != null) { chatAdapter.notifyDataSetChanged(); } return; }',
    )

    # 4. Метка «🗑 удалено» прямо рядом со временем в пузыре сообщения
    cell_path = rel("TMessagesProj/src/main/java/org/telegram/ui/Cells/ChatMessageCell.java")
    replace_in_file(
        cell_path,
        r'(currentTimeString\s*=\s*LocaleController\.getInstance\(\)\.getFormatterDay\(\)\.format\([^;]+;)',
        r'\1\n        currentTimeString = org.telegram.messenger.DarknessConfig.decorateTimeString(currentTimeString, messageObject.getDialogId(), messageObject.getId());',
    )

    # 5. Smooth Inertial Scrolling Animation на все списки чатов и сообщений
    rlv_path = rel("TMessagesProj/src/main/java/org/telegram/ui/Components/RecyclerListView.java")
    replace_in_file(
        rlv_path,
        r'(setVerticalScrollBarEnabled\(false\);)',
        r'\1\n        org.telegram.ui.DarknessScrollPhysics.attach(this);',
    )

    # 6. Усиленный iOS Glass интерфейс (всплывающие меню, поле ввода, монохромная тема без неона)
    popup_path = rel("TMessagesProj/src/main/java/org/telegram/ui/ActionBar/ActionBarPopupWindow.java")
    replace_in_file(
        popup_path,
        r'(setBackgroundDrawable\(backgroundDrawable\);)',
        r'\1\n        if (getContentView() != null) { org.telegram.ui.DarknessGlass.applySurface(getContentView(), 20f, false); org.telegram.ui.DarknessGlass.animatePopupAppear(getContentView()); }',
    )

    enter_path = rel("TMessagesProj/src/main/java/org/telegram/ui/Components/ChatActivityEnterView.java")
    replace_in_file(
        enter_path,
        r'(messageEditText\s*=\s*new\s+EditField\([^;]+;)',
        r'\1\n        org.telegram.ui.DarknessGlass.applySurface(this, 24f, false);',
    )

    theme_path = rel("TMessagesProj/src/main/java/org/telegram/ui/ActionBar/Theme.java")
    replace_in_file(
        theme_path,
        r'(defaultColors\.put\(key_actionBarDefault,\s*)0x[0-9A-Fa-f]+(\);)',
        r'\g<1>0xB8111114\2',
    )
    replace_in_file(
        theme_path,
        r'(defaultColors\.put\(key_chat_messagePanelBackground,\s*)0x[0-9A-Fa-f]+(\);)',
        r'\g<1>0xB8111114\2',
    )
    replace_in_file(
        theme_path,
        r'(defaultColors\.put\(key_windowBackgroundWhite,\s*)0xFF1[0-9A-Fa-f]{5}(\);)',
        r'\g<1>0xFF0E0E11\2',
    )
    replace_in_file(
        theme_path,
        r'(defaultColors\.put\(key_windowBackgroundGray,\s*)0xFF[0-9A-Fa-f]{6}(\);)',
        r'\g<1>0xFF09090B\2',
    )

    # 7. Добавляем пункт «Настройки Darknessgram» в экран настроек и убираем нижний футер со ссылкой
    settings_path = rel("TMessagesProj/src/main/java/org/telegram/ui/SettingsActivity.java")
    replace_in_file(
        settings_path,
        r'(else\s+if\s*\(\s*position\s*==\s*notificationRow\s*\)\s*\{\s*presentFragment\(new\s+NotificationsSettingsActivity\(\)\);\s*\})',
        r'\1 else if (position == darknessSettingsRow) { presentFragment(new org.telegram.ui.DarknessSettingsActivity()); }',
    )
    replace_in_file(
        settings_path,
        r'(private\s+int\s+notificationRow;)',
        r'\1\n    private int darknessSettingsRow = -1;',
    )
    replace_in_file(
        settings_path,
        r'(notificationRow\s*=\s*rowCount\+\+;)',
        r'darknessSettingsRow = rowCount++;\n        \1',
    )
    replace_in_file(
        settings_path,
        r'(if\s*\(\s*position\s*==\s*notificationRow\s*\)\s*\{)',
        r'if (position == darknessSettingsRow) { textCell.setTextAndIcon("Настройки Darknessgram", R.drawable.msg_settings, true); } else \1',
    )
    # Очищаем нижнюю строку версии/ссылки в SettingsActivity, если она ведёт на GitHub NovaGram
    replace_in_file(
        settings_path,
        r'("Darknessgram for Android[^"]*")',
        r'"Darknessgram · iOS Glass Edition"',
    )


if __name__ == "__main__":
    rebrand_and_localize_resources()
    scrub_novagram_and_github_in_code()
    patch_build_vars()
    setup_signing()
    patch_package_id()
    inject_features()
    print("Darknessgram (Ghost Mode + Anti-Delete + iOS Glass + Russian UI) patch complete.")
