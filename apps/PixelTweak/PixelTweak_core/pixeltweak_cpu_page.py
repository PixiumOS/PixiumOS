"""Вкладка «CPU», включая управление power-profiles-daemon."""
import re

from pixeltweak_config import CPU_APPLY_PATH, CPU_CONF, CPU_ORIG, CPU_UNIT, PPD_UNIT
from pixeltweak_cpu_core import (CPU_UNIT_TEXT, _cpu_dirs, _cpu_governors_now, _cpu_hw_khz,
                                 _cpu_limits_mhz, cpu_conf_text, cpupower_live_info, ppd_installed)
from pixeltweak_gi import Adw, Gtk
from pixeltweak_jobs import apply_job
from pixeltweak_jobs_base import bg, btn_enable
from pixeltweak_ops import C, D, W
from pixeltweak_state import state
from pixeltweak_system import service_active, service_masked
from pixeltweak_ui import ask, toast
from pixeltweak_utils import read_file
from pixeltweak_widgets import action_button, add_refresh, make_status_row, set_status_async


# Governor и пределы частот; исходные значения сохраняются для сброса.
def page_cpupower() -> Adw.PreferencesPage:
    page = Adw.PreferencesPage(title="CPU", icon_name="cpu-symbolic")
    group = Adw.PreferencesGroup(
        title="Управление частотой CPU",
        description="Запись напрямую в sysfs (cpupower не нужен) · сохраняется после перезагрузки",
    )
 
    status = make_status_row("cpu-symbolic")
    group.add(status)
 
    dirs = _cpu_dirs()
    available = bool(dirs)
    base = dirs[0] if dirs else None
 
    govs_str = read_file(f"{base}/scaling_available_governors").strip() if base else ""
    govs = govs_str.split() if govs_str else ["performance", "powersave", "schedutil"]
    gnow = _cpu_governors_now()
    current_gov = sorted(gnow)[0] if gnow else ""
 
    hw_lo_khz, hw_hi_khz = _cpu_hw_khz()
    hw_lo, hw_hi = hw_lo_khz // 1000, hw_hi_khz // 1000
    if not hw_lo or not hw_hi or hw_hi <= hw_lo:
        hw_lo, hw_hi = 400, 6000
 
    gov_row = Adw.ComboRow(title="Губернатор частоты")
    gov_row.set_model(Gtk.StringList.new(govs))
    if current_gov in govs:
        gov_row.set_selected(govs.index(current_gov))
    gov_row.set_subtitle(f"сейчас: {current_gov or '?'}")
    group.add(gov_row)
 
    min_now, max_now = _cpu_limits_mhz()
    range_note = f"допустимо {hw_lo}–{hw_hi} (для каждого ядра — по его пределам)"
 
    min_row = Adw.SpinRow.new_with_range(hw_lo, hw_hi, 100)
    min_row.set_title("Мин. частота (МГц)")
    min_row.set_value(min_now or hw_lo)
    min_row.set_subtitle(f"сейчас: {min_now or '?'} МГц · {range_note}")
    group.add(min_row)
 
    max_row = Adw.SpinRow.new_with_range(hw_lo, hw_hi, 100)
    max_row.set_title("Макс. частота (МГц)")
    max_row.set_value(max_now or hw_hi)
    max_row.set_subtitle(f"сейчас: {max_now or '?'} МГц · {range_note}")
    group.add(max_row)
 
    # ── конфликт с power-profiles-daemon (через mask/unmask) ─────────
    ppd = {"enabled": None, "active": False}
    ppd_btn = None
    ppd_row = None
 
    def refresh_ppd():
        if ppd_btn is None:
            return
 
        def check():
            return service_active(PPD_UNIT), service_masked(PPD_UNIT)
 
        def done(res):
            act, masked = res if isinstance(res, tuple) else (False, False)
            ppd["enabled"] = act or not masked
            ppd["active"] = act
            if act:
                ppd_row.set_subtitle(
                    "⚠ активен: переключение профиля питания в GNOME (экономия / баланс / "
                    "производительность) перезапишет governor и частоты. Наш сервис применяет "
                    "настройки только при загрузке (после ppd) — после смены профиля нажмите "
                    "«Применить» снова или отключите службу")
            elif masked:
                ppd_row.set_subtitle("замаскирован (mask): GNOME не сможет запустить службу по D-Bus, "
                                     "настройки CPU не будут перебиваться")
            else:
                ppd_row.set_subtitle(
                    "⚠ сейчас остановлен, но не замаскирован: GNOME может запустить его по D-Bus "
                    "и сбросить governor/частоты")
            ppd_btn.set_label("Отключить" if ppd["enabled"] else "Включить")
            btn_enable(ppd_btn, True)
        bg(check, done)
 
    def refresh():
        set_status_async(status, cpupower_live_info)
        d = _cpu_dirs()
        if d:
            g = _cpu_governors_now()
            gov_row.set_subtitle(f"сейчас: {', '.join(sorted(g)) or '?'}")
            mn, mx = _cpu_limits_mhz()
            min_row.set_subtitle(f"сейчас: {mn or '?'} МГц · {range_note}")
            max_row.set_subtitle(f"сейчас: {mx or '?'} МГц · {range_note}")
        refresh_ppd()
 
    def apply(btn):
        # всё «текущее» читаем в момент клика — иначе в cpu.orig.conf попадут устаревшие значения
        cur_dirs = _cpu_dirs()
        cur_hw_lo_khz, cur_hw_hi_khz = _cpu_hw_khz()
        if not cur_dirs or not cur_hw_lo_khz or not cur_hw_hi_khz:
            toast("CPU: cpufreq недоступен в этой системе")
            return
        lo = int(min_row.get_value())
        hi = int(max_row.get_value())
        if lo >= hi:
            toast("CPU: минимум должен быть меньше максимума")
            return
        gov = govs[gov_row.get_selected()]
        if not re.fullmatch(r"[a-z_]+", gov):
            toast("CPU: странное имя governor'а")
            return
        cur_gnow = _cpu_governors_now()
        cur_min_mhz, cur_max_mhz = _cpu_limits_mhz()
        orig_gov = next(iter(cur_gnow)) if len(cur_gnow) == 1 else ""
        orig_lo_khz = cur_min_mhz * 1000 if cur_min_mhz else cur_hw_lo_khz
        orig_hi_khz = cur_max_mhz * 1000 if cur_max_mhz else cur_hw_hi_khz
        ops = [
            W(CPU_ORIG, cpu_conf_text(orig_gov, orig_lo_khz, orig_hi_khz,
                                      "# PixelTweak: исходные значения CPU"),
              only_if_missing=True),
            W(CPU_CONF, cpu_conf_text(gov, lo * 1000, hi * 1000)),
            W(CPU_UNIT, CPU_UNIT_TEXT),
            C([CPU_APPLY_PATH]),
            C(["systemctl", "daemon-reload"]),
            C(["systemctl", "enable", "pixeltweak-cpu.service"]),
        ]
        ok_text = f"CPU: {gov}, {lo}–{hi} МГц (сохранено и после перезагрузки)"
        if ppd.get("active"):
            ok_text = f"CPU: {gov}, {lo}–{hi} МГц · ⚠ power-profiles-daemon активен: смена профиля в GNOME это сбросит"
        apply_job(btn, ops, ok_text, "CPU", after=lambda ok: refresh())
 
    def reset(btn):
        def go(_rid):
            ops = [
                C([CPU_APPLY_PATH, CPU_ORIG], if_exists=CPU_ORIG),
                # нет сохранённых исходных значений — реальный сброс к аппаратным пределам
                C([CPU_APPLY_PATH, "--reset"], if_missing=CPU_ORIG),
                C(["systemctl", "disable", "--now", "pixeltweak-cpu.service"], ignore=True),
                D(CPU_UNIT),
                D(CPU_CONF),
                D(CPU_ORIG),
                C(["systemctl", "daemon-reload"]),
            ]
            apply_job(btn, ops, "CPU: сброшено, сервис автозагрузки удалён", "CPU: сброс",
                      after=lambda ok: refresh())
        ask(btn.get_root(), "Сбросить настройки CPU?",
            "Governor и пределы частоты вернутся к значениям, которые были до первого применения "
            "(если исходные не сохранены — к аппаратным пределам и стандартному governor'у). "
            "Сервис автозагрузки будет удалён.",
            [("reset", "Сбросить", True)], go)
 
    apply_btn = action_button(group, "Применить к CPU", "Применить", apply)
    btn_enable(apply_btn, available)
    action_button(group, "Сбросить к исходным и удалить сервис", "↩ Сбросить", reset, css=None)
 
    if ppd_installed():
        ppd_row = Adw.ActionRow(title="power-profiles-daemon")
        ppd_row.set_subtitle("…")
        ppd_btn = Gtk.Button(label="…")
        ppd_btn.set_valign(Gtk.Align.CENTER)
        ppd_btn._pt_enabled = False
        ppd_btn.set_sensitive(False)
        state.action_buttons.append(ppd_btn)
 
        def ppd_click(btn):
            disable = ppd["enabled"]
 
            def go(_rid):
                if disable:
                    ops = [
                        C(["systemctl", "disable", "--now", PPD_UNIT], ignore=True),
                        C(["systemctl", "mask", PPD_UNIT]),
                    ]
                    ok_msg = "power-profiles-daemon отключён и замаскирован (mask)"
                else:
                    ops = [
                        C(["systemctl", "unmask", PPD_UNIT]),
                        C(["systemctl", "enable", "--now", PPD_UNIT]),
                    ]
                    ok_msg = "power-profiles-daemon размаскирован и включён"
                apply_job(btn, ops, ok_msg, "power-profiles-daemon",
                          after=lambda ok: refresh_ppd())
            if disable:
                ask(btn.get_root(), "Отключить и замаскировать power-profiles-daemon?",
                    "Служба будет остановлена и замаскирована (systemctl mask), чтобы GNOME "
                    "не мог перезапустить её через D-Bus и сбросить governor. "
                    "Переключатель профилей питания в настройках GNOME перестанет работать. "
                    "Включить обратно можно этой же кнопкой.",
                    [("off", "Отключить", True)], go)
            else:
                go("on")
        ppd_btn.connect("clicked", lambda b: ppd_click(b))
        ppd_row.add_suffix(ppd_btn)
        group.add(ppd_row)
 
    refresh()
    add_refresh(group, refresh)
    page.add(group)
    return page
