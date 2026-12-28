"""Информационная страница CacheClean."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import cairo
import os
from gi.repository import Adw, Gdk, GdkPixbuf, Gtk
from pixium_bootstrap import Pango, PangoCairo
from pixium_i18n import load_lang


# ======================================================================
# CacheClean (integrated from about.sh)
# ======================================================================
_CC_KEYS = ("win", "intro", "b1", "b2", "b3", "t_timer", "t_manual", "t_log")

_CC_TX_ROWS = {
    "ru": ("cacheclean — информация",
           "Работает в фоне, вручную ничего запускать не нужно.",
           "• Очищает кэш памяти каждые 15 минут",
           "• Запускается автоматически после перезагрузки",
           "• Присылает уведомления о свободной памяти",
           "Проверить таймер:", "Запустить очистку вручную:", "Посмотреть лог:"),
    "uk": ("cacheclean — інформація",
           "Працює у фоні, вручну нічого запускати не потрібно.",
           "• Очищує кеш пам’яті кожні 15 хвилин",
           "• Запускається автоматично після перезавантаження",
           "• Надсилає сповіщення про вільну пам’ять",
           "Перевірити таймер:", "Запустить очищення вручну:", "Переглянути лог:"),
    "en": ("cacheclean — information",
           "Runs in the background, nothing to launch manually.",
           "• Clears the memory cache every 15 minutes",
           "• Starts automatically after reboot",
           "• Sends notifications about free memory",
           "Check the timer:", "Run cleaning manually:", "View the log:"),
    "fr": ("cacheclean — informations",
           "Fonctionne en arrière-plan, rien à lancer manuellement.",
           "• Vide le cache mémoire toutes les 15 minutes",
           "• Démarre automatiquement après le redémarrage",
           "• Envoie des notifications sur la mémoire libre",
           "Vérifier le minuteur :", "Lancer le nettoyage manuellement :", "Consulter le journal :"),
    "es": ("cacheclean — información",
           "Funciona en segundo plano, no hace falta iniciar nada manualmente.",
           "• Limpia la caché de memoria cada 15 minutos",
           "• Se inicia automáticamente tras reiniciar",
           "• Envía notificaciones sobre la memoria libre",
           "Comprobar el temporizador:", "Ejecutar la limpieza manualmente:", "Ver el registro:"),
    "pt": ("cacheclean — informações",
           "Funciona em segundo plano, não é preciso iniciar nada manualmente.",
           "• Limpa o cache de memória a cada 15 minutos",
           "• Inicia automaticamente após a reinicialização",
           "• Envia notificações sobre a memória livre",
           "Verificar o temporizador:", "Executar a limpeza manualmente:", "Ver o registro:"),
    "de": ("cacheclean — Informationen",
           "Läuft im Hintergrund, es muss nichts manuell gestartet werden.",
           "• Leert den Speicher-Cache alle 15 Minuten",
           "• Startet nach einem Neustart automatisch",
           "• Sendet Benachrichtigungen über freien Speicher",
           "Timer prüfen:", "Bereinigung manuell starten:", "Protokoll anzeigen:"),
    "fi": ("cacheclean — tiedot",
           "Toimii taustalla, mitään ei tarvitse käynnistää käsin.",
           "• Tyhjentää muistivälimuistin 15 minuutin välein",
           "• Käynnistyy automaattisesti uudelleenkäynnistyksen jälkeen",
           "• Lähettää ilmoituksia vapaasta muistista",
           "Tarkista ajastin:", "Suorita puhdistus käsin:", "Katso loki:"),
    "id": ("cacheclean — informasi",
           "Berjalan di latar belakang, tidak perlu menjalankan apa pun secara manual.",
           "• Membersihkan cache memori setiap 15 menit",
           "• Berjalan otomatis setelah reboot",
           "• Mengirim notifikasi tentang memori bebas",
           "Periksa timer:", "Jalankan pembersihan secara manual:", "Lihat log:"),
    "zh_CN": ("cacheclean — 信息",
              "在后台运行，无需手动启动任何东西。",
              "• 每 15 分钟清理一次内存缓存",
              "• 重启后自动启动",
              "• 发送可用内存通知",
              "检查定时器：", "手动运行清理：", "查看日志："),
    "hi": ("cacheclean — जानकारी",
           "बैकग्राउंड में चलता है, कुछ भी हाथ से शुरू करने की ज़रूरत नहीं।",
           "• हर 15 मिनट में मेमोरी कैश साफ़ करता है",
           "• रीबूट के बाद अपने-आप शुरू हो जाता है",
           "• खाली मेमोरी की सूचनाएँ भेजता है",
           "टाइमर जाँचें:", "सफ़ाई हाथ से चलाएँ:", "लॉग देखें:"),
    "ko": ("cacheclean — 정보",
           "백그라운드에서 동작하므로 직접 실행할 필요가 없습니다.",
           "• 15분마다 메모리 캐시를 정리합니다",
           "• 재부팅 후 자동으로 시작됩니다",
           "• 여유 메모리에 대한 알림을 보냅니다",
           "타이머 확인:", "수동으로 정리 실행:", "로그 보기:"),
    "tr": ("cacheclean — bilgi",
           "Arka planda çalışır, elle bir şey başlatmanız gerekmez.",
           "• Bellek önbelleğini her 15 dakikada bir temizler",
           "• Yeniden başlatmadan sonra otomatik başlar",
           "• Boş bellek hakkında bildirim gönderir",
           "Zamanlayıcıyı kontrol et:", "Temizliği elle çalıştır:", "Günlüğü görüntüle:"),
    "ja": ("cacheclean — 情報",
           "バックグラウンドで動作するため、手動で起動する必要はありません。",
           "• 15分ごとにメモリキャッシュを消去します",
           "• 再起動後に自動で起動します",
           "• 空きメモリについて通知します",
           "タイマーを確認：", "手動でクリーニングを実行：", "ログを表示："),
}

_CC_TX = {code: dict(zip(_CC_KEYS, row)) for code, row in _CC_TX_ROWS.items()}

_CC_TITLE_FONT = "Ubuntu Bold, DejaVu Sans Bold, Sans Bold 28"

_CC_TITLE_TEXT = "cacheclean"

_CC_GRADIENT_STOPS = [
    (0.00, (0xa8 / 255, 0x55 / 255, 0xf7 / 255)),
    (0.25, (0xba / 255, 0x5c / 255, 0xc0 / 255)),
    (0.50, (0xd0 / 255, 0x64 / 255, 0x86 / 255)),
    (0.75, (0xe4 / 255, 0x6b / 255, 0x50 / 255)),
    (1.00, (0xf9 / 255, 0x73 / 255, 0x16 / 255)),
]


def _cc_tx(key):
    lang = load_lang()
    return _CC_TX.get(lang, _CC_TX["ru"]).get(key) or _CC_TX["ru"][key]


def _cc_build_text():
    return (
        _cc_tx("intro") + "\n\n"
        + _cc_tx("b1") + "\n"
        + _cc_tx("b2") + "\n"
        + _cc_tx("b3") + "\n\n"
        + _cc_tx("t_timer") + "\n"
        + "systemctl list-timers cacheclean.timer\n\n"
        + _cc_tx("t_manual") + "\n"
        + "sudo systemctl start cacheclean.service\n\n"
        + _cc_tx("t_log") + "\n"
        + "journalctl -u cacheclean.service -n 30 --no-pager"
    )


def _cc_make_gradient_title():
    if PangoCairo is None:
        lbl = Gtk.Label()
        lbl.set_markup(f"<b><span size='x-large'>{_CC_TITLE_TEXT}</span></b>")
        return lbl

    area = Gtk.DrawingArea()
    area.set_halign(Gtk.Align.CENTER)
    font = Pango.FontDescription(_CC_TITLE_FONT)
    probe = area.create_pango_layout(_CC_TITLE_TEXT)
    probe.set_font_description(font)
    w, h = probe.get_pixel_size()
    area.set_content_width(w + 4)
    area.set_content_height(h + 6)

    def on_draw(_widget, cr, width, height):
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(font)
        layout.set_text(_CC_TITLE_TEXT, -1)
        tw, th = layout.get_pixel_size()
        x = (width - tw) / 2
        y = (height - th) / 2
        grad = cairo.LinearGradient(x, 0, x + tw, 0)
        for pos, (r, g, b) in _CC_GRADIENT_STOPS:
            grad.add_color_stop_rgb(pos, r, g, b)
        cr.move_to(x, y)
        PangoCairo.layout_path(cr, layout)
        cr.set_source(grad)
        cr.fill()

    area.set_draw_func(on_draw)
    return area


class CacheCleanView(Gtk.Box):
    """Embedded CacheClean info view (integrated from about.sh)."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        vbox = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=15,
            margin_top=24,
            margin_bottom=24,
            margin_start=24,
            margin_end=24,
            halign=Gtk.Align.CENTER,
        )
        icon_path = "/usr/share/icons/cacheclean.png"
        if os.path.isfile(icon_path):
            try:
                orig_pb = GdkPixbuf.Pixbuf.new_from_file(icon_path)
                icon_area = Gtk.DrawingArea()
                icon_area.set_content_width(96)
                icon_area.set_content_height(96)
                icon_area.set_halign(Gtk.Align.CENTER)

                def _draw_icon(_w, cr, width, height, pb=orig_pb):
                    pw, ph = pb.get_width(), pb.get_height()
                    if pw <= 0 or ph <= 0:
                        return
                    s = min(width / pw, height / ph)
                    cr.save()
                    cr.translate((width - pw * s) / 2, (height - ph * s) / 2)
                    cr.scale(s, s)
                    Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                    cr.get_source().set_filter(cairo.FILTER_NEAREST)
                    cr.paint()
                    cr.restore()

                icon_area.set_draw_func(_draw_icon)
                vbox.append(icon_area)
            except Exception as e:
                print(f"Ошибка загрузки иконки: {e}")

        vbox.append(_cc_make_gradient_title())

        label = Gtk.Label(label=_cc_build_text(), selectable=True, wrap=True,
                          max_width_chars=52, xalign=0, halign=Gtk.Align.START)
        vbox.append(label)

        clamp = Adw.Clamp(maximum_size=640, child=vbox)
        scroll = Gtk.ScrolledWindow(hexpand=True, vexpand=True, child=clamp)
        self.append(scroll)
