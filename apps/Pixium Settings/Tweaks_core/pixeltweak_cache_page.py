"""Вкладка «Cache»: таймер очистки кэша."""
import os

from pixeltweak_cache_core import (DROPIN_TPL, SVC_CONTENT, TIMER_TPL, _timer_dropins,
                                   cacheclean_live_info, timer_effective)
from pixeltweak_config import (CACHECLEAN_DROPIN_PT, CACHECLEAN_SCRIPT, CACHECLEAN_SVC,
                               CACHECLEAN_TIMER)
from pixeltweak_gi import Adw, Gtk
from pixeltweak_jobs import apply_job
from pixeltweak_jobs_base import bg
from pixeltweak_ops import C, D, R, W
from pixeltweak_system import service_active
from pixeltweak_ui import ask
from pixeltweak_widgets import action_button, add_refresh, add_rollback, make_status_row, set_status_async


# Интервал меняется только через собственный drop-in PixelTweak.
def page_cacheclean() -> Adw.PreferencesPage:
    page = Adw.PreferencesPage(title="Cache", icon_name="user-trash-symbolic")
    group = Adw.PreferencesGroup(
        title="Очистка кэша",
        description=f"Скрипт: {CACHECLEAN_SCRIPT} · сброс кэша обычно не ускоряет систему",
    )
 
    status = make_status_row("user-trash-symbolic")
    group.add(status)
 
    intervals = {
        "Каждые 30 минут": "30min",
        "Каждый час":      "1h",
        "Каждые 3 часа":   "3h",
        "Каждые 6 часов":  "6h",
        "Каждые 12 часов": "12h",
        "Раз в сутки":     "24h",
    }
    # labels/values пересобираются: если текущий интервал нестандартный (или их несколько),
    # добавляется пункт «Текущее: …» (значение None = «ничего не менять»)
    state = {"labels": list(intervals.keys()), "values": list(intervals.values())}
 
    enable_row = Adw.SwitchRow(title="Включить таймер")
    enable_row.set_subtitle("сейчас: …")
    group.add(enable_row)
 
    interval_row = Adw.ComboRow(title="Интервал")
    group.add(interval_row)
 
    def rebuild_intervals():
        eff = timer_effective()["OnUnitActiveSec"]
        labels = list(intervals.keys())
        values = list(intervals.values())
        if len(eff) == 1 and eff[0] in values:
            sel = values.index(eff[0])
        elif eff:
            labels.append("Текущее: " + " + ".join(eff))
            values.append(None)
            sel = len(labels) - 1
        else:
            sel = values.index("30min")  # по умолчанию 30 минут
        state["labels"], state["values"] = labels, values
        interval_row.set_model(Gtk.StringList.new(labels))
        interval_row.set_selected(sel)
        note = ""
        drop = [os.path.basename(p) for p in _timer_dropins()]
        if drop:
            note = " · drop-in: " + ", ".join(drop)
        interval_row.set_subtitle(f"сейчас: {labels[sel]}{note}")
 
    rebuild_intervals()
 
    def sync_enable():
        """Состояние таймера читаем в фоне (systemctl может тормозить)."""
        def done(res):
            active = res is True
            enable_row.set_active(active)
            enable_row.set_subtitle(f"сейчас: {'активен' if active else 'выключен'}")
        bg(lambda: service_active("cacheclean.timer"), done)
 
    def refresh():
        set_status_async(status, cacheclean_live_info)
    refresh()
    sync_enable()
 
    def save(btn):
        sel = interval_row.get_selected()
        values = state["values"]
        chosen = values[sel] if 0 <= sel < len(values) else None
        enable = enable_row.get_active()
 
        # Базовые service/timer и cacheclean.sh НЕ перезаписываются — создаются только при отсутствии.
        ops = [W(CACHECLEAN_SVC, SVC_CONTENT, only_if_missing=True)]
        base_text = None
        if not os.path.exists(CACHECLEAN_TIMER):
            base_text = TIMER_TPL.format(interval="30min")
            ops.append(W(CACHECLEAN_TIMER, base_text, only_if_missing=True))
 
        # Интервал меняем только через собственный drop-in и только если итоговое значение
        # (база + все drop-in'ы) отличается от выбранного. Чужие drop-in'ы (30min.conf) не трогаем.
        dropin_written = False
        if chosen is not None:
            eff = timer_effective(base_text)["OnUnitActiveSec"]
            if eff != [chosen]:
                ops.append(W(CACHECLEAN_DROPIN_PT, DROPIN_TPL.format(interval=chosen)))
                dropin_written = True
 
        ops.append(C(["systemctl", "daemon-reload"]))
        ops.append(C(["systemctl", "enable" if enable else "disable", "--now", "cacheclean.timer"]))
        if enable and dropin_written:
            # новый интервал подхватывается уже работающим таймером только после перезапуска
            ops.append(C(["systemctl", "restart", "cacheclean.timer"]))
 
        def after(ok):
            rebuild_intervals()
            refresh()
            sync_enable()
 
        shown = chosen if chosen else "интервал без изменений"
        ok_text = f"Таймер включён ({shown})" if enable else "Таймер выключен"
        apply_job(btn, ops, ok_text, "cacheclean", after=after)
 
    def clean_now(btn):
        apply_job(btn, [C([CACHECLEAN_SCRIPT])], "Кэш очищен", "Очистка кэша")
 
    def remove_timer(btn):
        def go(_rid):
            ops = [
                C(["systemctl", "disable", "--now", "cacheclean.timer"], ignore=True),
                D(CACHECLEAN_TIMER),
                D(CACHECLEAN_SVC),
                D(CACHECLEAN_DROPIN_PT),
                C(["systemctl", "daemon-reload"]),
            ]
 
            def after(ok):
                rebuild_intervals()
                refresh()
                sync_enable()
            apply_job(btn, ops, "Таймер и сервис очистки удалены", "cacheclean: удаление", after=after)
        ask(btn.get_root(), "Удалить таймер очистки кэша?",
            "Таймер отключится, файлы cacheclean.timer, cacheclean.service и drop-in "
            "99-pixeltweak.conf будут удалены (копии останутся в бэкапах). Скрипт cacheclean.sh "
            "и чужие drop-in'ы (например 30min.conf) не затрагиваются.",
            [("rm", "Удалить", True)], go)
 
    def refresh_all():
        rebuild_intervals()
        refresh()
        sync_enable()
 
    def cache_rollback_ops(mode):
        # Откатывается только drop-in PixelTweak: cacheclean.sh, базовые юниты и чужие
        # drop-in'ы (30min.conf) не затрагиваются.
        ops = [R(CACHECLEAN_DROPIN_PT, mode),
               C(["systemctl", "daemon-reload"], requires_prev=True)]
        if service_active("cacheclean.timer"):
            ops.append(C(["systemctl", "restart", "cacheclean.timer"], ignore=True))
        return ops, "Cache: drop-in PixelTweak откачен (скрипт и остальные drop-in не тронуты)"
 
    action_button(group, "Сохранить настройки таймера", "Сохранить", save)
    action_button(group, "Очистить кэш сейчас", "Очистить", clean_now, css="destructive-action")
    action_button(group, "Удалить таймер и сервис", "✖ Удалить", remove_timer, css=None)
    add_rollback(group, "Cache", cache_rollback_ops, refresh_all)
    add_refresh(group, refresh_all)
 
    page.add(group)
    return page
