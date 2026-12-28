"""Вкладка «ZRAM»."""
from pixeltweak_config import ZRAM_CONF
from pixeltweak_gi import Adw, Gtk
from pixeltweak_ini import ini_get, ini_set, read_ini
from pixeltweak_jobs import apply_job
from pixeltweak_ops import C, R, W
from pixeltweak_ui import ask, toast
from pixeltweak_utils import read_file
from pixeltweak_widgets import action_button, add_refresh, add_rollback, make_status_row, set_status_async
from pixeltweak_zram_core import _meminfo, zram_algos, zram_generator_installed, zram_live_info, zram_swap_info
from pixeltweak_zram_expr import eval_zram_size


# Размер и алгоритм ZRAM; применяет сразу, только если хватает RAM.
def page_zram() -> Adw.PreferencesPage:
    page = Adw.PreferencesPage(title="ZRAM", icon_name="drive-harddisk-symbolic")
    group = Adw.PreferencesGroup(title="ZRAM-генератор", description=ZRAM_CONF)
 
    status = make_status_row("drive-harddisk-symbolic")
    group.add(status)
 
    def refresh():
        set_status_async(status, zram_live_info)
    refresh()
 
    cfg = read_ini(ZRAM_CONF)
    size_val = ini_get(cfg, "zram0", "zram-size", "min(ram / 2, 4096)")
    algo_val = ini_get(cfg, "zram0", "compression-algorithm", "")
 
    size_row = Adw.EntryRow(title="Размер в MiB (например: ram / 2 или 4096)")
    size_row.set_text(size_val)
    group.add(size_row)
 
    algos, live_algo = zram_algos(algo_val)
    algo_row = Adw.ComboRow(title="Алгоритм сжатия (из ядра)")
    algo_row.set_model(Gtk.StringList.new(algos))
    pick = algo_val or live_algo or algos[0]
    if pick in algos:
        algo_row.set_selected(algos.index(pick))
    group.add(algo_row)
 
    def save(btn):
        if not zram_generator_installed():
            toast("Сначала: sudo apt install systemd-zram-generator")
            return
        size = size_row.get_text().strip()
        ram_mib = _meminfo("MemTotal") / 1024
        try:
            mib = eval_zram_size(size, ram_mib)
        except ValueError as e:
            toast(f"ZRAM: неверный размер — {e}")
            return
        if mib < 64 or mib > ram_mib * 4:
            toast(f"ZRAM: {int(mib)} MiB вне разумных пределов (64 MiB … 4×RAM)")
            return
        algo = algos[algo_row.get_selected()]
        text = ini_set(read_file(ZRAM_CONF), "zram0",
                       {"zram-size": size, "compression-algorithm": algo})
        write = W(ZRAM_CONF, text)
        reload_ = C(["systemctl", "daemon-reload"])
        active, used_kib = zram_swap_info()  # состояние на момент клика
 
        def save_only():
            apply_job(btn, [write, reload_],
                      "ZRAM: сохранено, применится после перезагрузки", "ZRAM",
                      after=lambda ok: refresh())
 
        def apply_now():
            act_now, _ = zram_swap_info()  # ещё раз — после диалога
            ops = [write, reload_]
            if act_now:
                ops.append(C(["systemctl", "stop", "dev-zram0.swap"], timeout=240))
            ops.append(C(["systemctl", "restart", "systemd-zram-setup@zram0.service"],
                         requires_prev=True, timeout=90))
            # включаем swap обратно в любом случае
            ops.append(C(["systemctl", "start", "dev-zram0.swap"], ignore=True))
            apply_job(btn, ops, f"ZRAM: применено ({int(mib)} MiB, {algo})", "ZRAM",
                      after=lambda ok: refresh())
 
        if not active:
            apply_now()
            return
        avail = _meminfo("MemAvailable")
        need = used_kib + 512 * 1024
        body = (f"Сейчас в ZRAM занято {used_kib // 1024} MB, свободно RAM ≈ {avail // 1024} MB. "
                "Для применения ZRAM-swap временно отключается: данные из него возвращаются в память.")
        options = [("save", "Только сохранить", False)]
        if avail >= need:
            body += " Памяти достаточно — можно применить сейчас."
            options.insert(0, ("now", "Применить сейчас", True))
        else:
            body += (f" Свободной RAM не хватает для безопасного перезапуска (нужно ≈ {need // 1024} MB), "
                     "иначе система может убить процессы. Настройка применится после перезагрузки.")
        ask(btn.get_root(), "Перезапустить ZRAM?", body, options,
            lambda rid: apply_now() if rid == "now" else save_only())
 
    # Откат: перезапуск zram только при достаточном запасе памяти.
    def zram_rollback_ops(mode):
        act_now, used_kib = zram_swap_info()
        avail = _meminfo("MemAvailable")
        ops = [R(ZRAM_CONF, mode), C(["systemctl", "daemon-reload"])]
        if not act_now or avail >= used_kib + 512 * 1024:
            if act_now:
                ops.append(C(["systemctl", "stop", "dev-zram0.swap"], timeout=240))
            # без if_exists: если конфиг удалён, работает штатный из пакета; если его нет вовсе —
            # получим честную ошибку, а swap попробуем вернуть следующим шагом
            ops.append(C(["systemctl", "restart", "systemd-zram-setup@zram0.service"],
                         requires_prev=True, timeout=90))
            ops.append(C(["systemctl", "start", "dev-zram0.swap"], ignore=True))
            return ops, "ZRAM: откат выполнен и применён"
        return ops, "ZRAM: конфиг откачен, размер обновится после перезагрузки (мало свободной RAM)"
 
    action_button(group, "Применить настройки", "Сохранить", save)
    add_rollback(group, "ZRAM", zram_rollback_ops, refresh)
    add_refresh(group, refresh)
    page.add(group)
    return page
