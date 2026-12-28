"""Вкладка «Ядро»."""
from pixeltweak_config import SYSCTL_CONF
from pixeltweak_gi import Adw
from pixeltweak_jobs import apply_job
from pixeltweak_ops import C, R, W
from pixeltweak_sysctl_core import SYSCTL_PARAMS, _read_proc, sysctl_managed
from pixeltweak_ui import toast
from pixeltweak_widgets import action_button, add_refresh, add_rollback


# Пишет только изменённые параметры, порядок dirty_* учитывается.
def page_sysctl() -> Adw.PreferencesPage:
    page = Adw.PreferencesPage(title="Ядро", icon_name="applications-system-symbolic")
    group = Adw.PreferencesGroup(
        title="Параметры vm.*",
        description=f"{SYSCTL_CONF} · в файл попадают только изменённые параметры",
    )
 
    def runtime(key, dflt):
        try:
            return int(_read_proc(key) or dflt)
        except ValueError:
            return dflt
 
    managed0 = sysctl_managed()
    rows = {}
    for key, lo, hi, step, dflt in SYSCTL_PARAMS:
        current = runtime(key, dflt)
        row = Adw.SpinRow.new_with_range(lo, hi, step)
        row.set_title(key)
        row.set_value(current)
        mark = " · задано PixelTweak" if key in managed0 else ""
        row.set_subtitle(f"в ядре сейчас: {current}{mark}")
        group.add(row)
        rows[key] = row
 
    def refresh():
        managed = sysctl_managed()
        for key, _lo, _hi, _st, dflt in SYSCTL_PARAMS:
            mark = " · задано PixelTweak" if key in managed else ""
            rows[key].set_subtitle(f"в ядре сейчас: {runtime(key, dflt)}{mark}")
 
    def save(btn):
        managed = sysctl_managed()
        now = {k: runtime(k, d) for k, _l, _h, _s, d in SYSCTL_PARAMS}
        vals = {}
        for key, row in rows.items():
            v = int(row.get_value())
            if key in managed or v != now[key]:
                vals[key] = v
        if not vals:
            toast("Ядро: нечего применять — значения совпадают с текущими")
            return
        eff_ratio = vals.get("vm.dirty_ratio", now["vm.dirty_ratio"])
        eff_bg = vals.get("vm.dirty_background_ratio", now["vm.dirty_background_ratio"])
        if eff_bg > eff_ratio:
            toast("Ядро: dirty_background_ratio не может быть больше dirty_ratio")
            return
        order = [k for k, *_ in SYSCTL_PARAMS if k in vals]
        if ("vm.dirty_ratio" in vals and "vm.dirty_background_ratio" in vals
                and vals["vm.dirty_ratio"] < now["vm.dirty_background_ratio"]):
            order.remove("vm.dirty_background_ratio")
            order.insert(order.index("vm.dirty_ratio"), "vm.dirty_background_ratio")
        lines = ["# Managed by PixelTweak"] + [f"{k} = {vals[k]}" for k in order]
        ops = [W(SYSCTL_CONF, "\n".join(lines) + "\n"),
               C(["sysctl", "-p", SYSCTL_CONF])]
        apply_job(btn, ops, f"Ядро: применено ({len(vals)} парам.)", "Ядро",
                  after=lambda ok: refresh())
 
    def rollback_ops(mode):
        d = {k: dflt for k, _l, _h, _s, dflt in SYSCTL_PARAMS}
        bgk, rk = "vm.dirty_background_ratio", "vm.dirty_ratio"
        ops = [R(SYSCTL_CONF, mode)]
        # Если файла больше нет — сначала значения ядра по умолчанию, затем sysctl --system
        # перечитает все остальные /etc/sysctl.d/* и перекроет их там, где они что-то задают.
        for key in ("vm.swappiness", "vm.vfs_cache_pressure"):
            ops.append(C(["sysctl", "-w", f"{key}={d[key]}"], if_missing=SYSCTL_CONF))
        ops.append(C(["sysctl", "-w", f"{rk}={d[rk]}"], if_missing=SYSCTL_CONF))
        ops.append(C(["sysctl", "-w", f"{bgk}={d[bgk]}"], if_missing=SYSCTL_CONF))
        # --system возвращает ненулевой код из-за посторонних конфигов — не считаем это провалом
        ops.append(C(["sysctl", "--system"], ignore=True))
        return ops
 
    action_button(group, "Применить параметры ядра", "Применить", save)
    add_rollback(group, "Ядро", rollback_ops, refresh)
    add_refresh(group, refresh)
    page.add(group)
    return page
