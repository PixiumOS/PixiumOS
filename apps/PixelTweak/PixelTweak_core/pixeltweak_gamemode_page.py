"""Вкладка «GameMode»."""
import os

from pixeltweak_config import GAMEMODE_CONF
from pixeltweak_gamemode_core import gamemode_live_info
from pixeltweak_gi import Adw, Gtk
from pixeltweak_ini import ini_get, ini_set, read_ini
from pixeltweak_jobs import apply_job
from pixeltweak_ops import R, W
from pixeltweak_ui import toast
from pixeltweak_utils import read_file
from pixeltweak_widgets import action_button, add_refresh, add_rollback, make_status_row, set_status_async


# renice, governor и softrealtime в gamemode.ini.
def page_gamemode() -> Adw.PreferencesPage:
    page = Adw.PreferencesPage(title="GameMode", icon_name="applications-games-symbolic")
    group = Adw.PreferencesGroup(
        title="Оптимизация для игр",
        description=(f"{GAMEMODE_CONF} · записываются только изменённые параметры\n"
                     "gamemoded не работает постоянно: он запускается по требованию для игры "
                     "(команда «gamemoderun %command%» в Steam или лаунчере). Новые настройки "
                     "подхватываются при следующем запуске демона."),
    )
 
    status = make_status_row("applications-games-symbolic")
    group.add(status)
 
    def refresh():
        set_status_async(status, gamemode_live_info)
    refresh()
 
    cfg = read_ini(GAMEMODE_CONF, inline=(";",))
    try:
        renice_raw = int(ini_get(cfg, "general", "renice", ""))
    except ValueError:
        renice_raw = None
    gov_raw = ini_get(cfg, "cpu", "desiredgov", "")
    soft_raw = ini_get(cfg, "general", "softrealtime", "")
 
    # renice в gamemode: 0…20, значение инвертируется (10 → nice -10), 0 = не менять.
    # Старые версии PixelTweak писали отрицательные числа — показываем модуль и поправим при сохранении.
    renice_init = abs(renice_raw) if renice_raw is not None else 0
    renice_row = Adw.SpinRow.new_with_range(0, 20, 1)
    renice_row.set_title("renice (0 = не менять)")
    renice_row.set_value(min(renice_init, 20))
    renice_row.set_subtitle("1–20: применяется как отрицательный nice (10 → −10); больше — выше приоритет")
    group.add(renice_row)
 
    avail = read_file("/sys/devices/system/cpu/cpu0/cpufreq/scaling_available_governors").split()
    govs = avail or ["performance", "powersave", "schedutil"]
    gov_init = gov_raw or "performance"
    if gov_init not in govs:
        govs.append(gov_init)
    gov_row = Adw.ComboRow(title="CPU governor во время игры")
    gov_row.set_subtitle("включается только пока работает игра под gamemode, потом возвращается прежний")
    gov_row.set_model(Gtk.StringList.new(govs))
    gov_row.set_selected(govs.index(gov_init))
    group.add(gov_row)
 
    soft_opts = ["auto", "on", "off"]
    soft_init = soft_raw if soft_raw in soft_opts else "auto"
    soft_row = Adw.ComboRow(title="softrealtime")
    soft_row.set_model(Gtk.StringList.new(soft_opts))
    soft_row.set_selected(soft_opts.index(soft_init))
    group.add(soft_row)
 
    def save(btn):
        # сравниваем с файлом в момент клика, а не с тем, что было при открытии окна
        cfg_cur = read_ini(GAMEMODE_CONF, inline=(";",))
        try:
            r_raw_cur = int(ini_get(cfg_cur, "general", "renice", ""))
        except ValueError:
            r_raw_cur = None
        r_cur = abs(r_raw_cur) if r_raw_cur is not None else 0
        gov_cur = ini_get(cfg_cur, "cpu", "desiredgov", "") or "performance"
        soft_cur = ini_get(cfg_cur, "general", "softrealtime", "")
        if soft_cur not in soft_opts:
            soft_cur = "auto"
 
        general, cpu = {}, {}
        renice = int(renice_row.get_value())
        if renice != r_cur or (r_raw_cur is not None and r_raw_cur < 0):
            general["renice"] = renice
        soft = soft_opts[soft_row.get_selected()]
        if soft != soft_cur:
            general["softrealtime"] = soft
        gov = govs[gov_row.get_selected()]
        if gov != gov_cur:
            cpu["desiredgov"] = gov
        if not general and not cpu and os.path.exists(GAMEMODE_CONF):
            toast("GameMode: изменений нет")
            return
        text = read_file(GAMEMODE_CONF)
        if not text.strip() and not general and not cpu:
            cpu["desiredgov"] = gov
        if general:
            text = ini_set(text, "general", general)
        if cpu:
            text = ini_set(text, "cpu", cpu)
        apply_job(btn, [W(GAMEMODE_CONF, text)],
                  "GameMode: сохранено, применится при следующем запуске игры через gamemoderun",
                  "GameMode", after=lambda ok: refresh())
 
    action_button(group, "Применить настройки", "Сохранить", save)
    add_rollback(group, "GameMode", lambda mode: [R(GAMEMODE_CONF, mode)], refresh)
    add_refresh(group, refresh)
    page.add(group)
    return page
