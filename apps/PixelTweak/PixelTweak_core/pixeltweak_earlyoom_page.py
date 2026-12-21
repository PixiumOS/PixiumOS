"""Вкладка «EarlyOOM»."""
import re
import shlex

from pixeltweak_config import EARLYOOM_CONF
from pixeltweak_earlyoom_core import DEFAULT_AVOID, earlyoom_live_info, join_num, parse_earlyoom, split_num
from pixeltweak_gi import Adw
from pixeltweak_jobs import apply_job
from pixeltweak_ops import C, R, W
from pixeltweak_ui import toast
from pixeltweak_utils import have, read_file
from pixeltweak_widgets import action_button, add_refresh, add_rollback, make_status_row, set_status_async


# Пороги памяти/swap и --avoid; прочие аргументы сохраняются.
def page_earlyoom() -> Adw.PreferencesPage:
    page = Adw.PreferencesPage(title="EarlyOOM", icon_name="security-high-symbolic")
    group = Adw.PreferencesGroup(title="Защита от OOM", description=EARLYOOM_CONF)
 
    status = make_status_row("security-high-symbolic")
    group.add(status)
 
    def refresh():
        set_status_async(status, earlyoom_live_info)
    refresh()
 
    existing = read_file(EARLYOOM_CONF)
    m_raw, s_raw, avoid_now, _extra_args = parse_earlyoom(existing)
    m_now, m_tail = split_num(m_raw)
    s_now, s_tail = split_num(s_raw)
 
    mem_row = Adw.SpinRow.new_with_range(1, 50, 1)
    mem_row.set_title("Порог свободной памяти (%) -m")
    mem_row.set_value(m_now)
    mem_row.set_subtitle("если свободно меньше — убиваем процесс"
                         + (f" · сохраняется «{m_tail}»" if m_tail else ""))
    group.add(mem_row)
 
    swap_row = Adw.SpinRow.new_with_range(1, 50, 1)
    swap_row.set_title("Порог свободного swap (%) -S")
    swap_row.set_value(s_now)
    swap_row.set_subtitle("аналогично для swap"
                          + (f" · сохраняется «{s_tail}»" if s_tail else ""))
    group.add(swap_row)
 
    avoid_row = Adw.EntryRow(title="Не убивать (regex) --avoid")
    avoid_row.set_text(avoid_now if avoid_now is not None else DEFAULT_AVOID)
    group.add(avoid_row)
 
    def save(btn):
        if not have("earlyoom"):
            toast("Сначала: sudo apt install earlyoom")
            return
        avoid = avoid_row.get_text().strip()
        if re.search(r"""['"\\\n\r]""", avoid) or any(b in avoid for b in ("`", "$(", "${")):
            toast("--avoid: нельзя кавычки, обратный слэш, переводы строк и подстановки команд")
            return
        # файл и «хвосты» порогов читаем в момент клика
        cur = read_file(EARLYOOM_CONF)
        m_raw_cur, s_raw_cur, _av_cur, extra_cur = parse_earlyoom(cur)
        _, m_tail_cur = split_num(m_raw_cur)
        _, s_tail_cur = split_num(s_raw_cur)
        parts = ["-m", join_num(int(mem_row.get_value()), m_tail_cur),
                 "-S", join_num(int(swap_row.get_value()), s_tail_cur)]
        if avoid:
            parts += ["--avoid", avoid]
        parts += extra_cur
        args = " ".join(shlex.quote(p) for p in parts)
        if '"' in args:
            toast("earlyoom: в аргументах есть двойная кавычка, запись отменена")
            return
        new_line = f'EARLYOOM_ARGS="{args}"'
        # Оставляем только комментарии и единственную строку EARLYOOM_ARGS
        kept = [l for l in cur.splitlines() if not l.strip() or l.strip().startswith("#")]
        if not kept:
            kept = ["# Managed by PixelTweak"]
        text = "\n".join(kept + [new_line]) + "\n"
        ops = [W(EARLYOOM_CONF, text), C(["systemctl", "restart", "earlyoom.service"])]
        apply_job(btn, ops, "EarlyOOM: применено и перезапущено", "EarlyOOM",
                  after=lambda ok: refresh())
 
    action_button(group, "Применить настройки", "Применить", save)
    add_rollback(group, "EarlyOOM",
                 lambda mode: [R(EARLYOOM_CONF, mode),
                               C(["systemctl", "restart", "earlyoom.service"])],
                 refresh)
    add_refresh(group, refresh)
    page.add(group)
    return page
