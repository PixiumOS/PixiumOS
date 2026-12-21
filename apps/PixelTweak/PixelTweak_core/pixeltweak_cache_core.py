"""cacheclean: шаблоны юнитов и чтение состояния таймера."""
import glob
import os
import re
import subprocess
from datetime import datetime

from pixeltweak_config import CACHECLEAN_DROPIN_DIR, CACHECLEAN_SCRIPT, CACHECLEAN_TIMER
from pixeltweak_system import service_active
from pixeltweak_utils import read_file


SVC_CONTENT = f"""[Unit]
Description=Clean page cache, dentries and inodes
 
[Service]
Type=oneshot
ExecStart={CACHECLEAN_SCRIPT}
"""
 
# Базовый таймер создаётся ТОЛЬКО если его ещё нет (существующий не перезаписывается).
TIMER_TPL = """[Unit]
Description=Periodic cache cleaning
 
[Timer]
OnBootSec=5min
OnUnitActiveSec={interval}
Unit=cacheclean.service
 
[Install]
WantedBy=timers.target
"""
 
# Собственный drop-in PixelTweak: сбрасывает накопленные OnUnitActiveSec и задаёт новый.
# OnBootSec не трогаем — чужие drop-in'ы (например 30min.conf со сбросом OnBootSec=) остаются в силе.
DROPIN_TPL = """# Managed by PixelTweak
[Timer]
OnUnitActiveSec=
OnUnitActiveSec={interval}
"""
 
 
def _busctl_u64(unit: str, iface: str, prop: str) -> int:
    path = "/org/freedesktop/systemd1/unit/" + unit.replace(".", "_2e")
    r = subprocess.run(
        ["busctl", "--system", "get-property", "org.freedesktop.systemd1",
         path, iface, prop],
        capture_output=True, text=True, timeout=2,
    )
    parts = r.stdout.split()
    if r.returncode != 0 or len(parts) < 2:
        return 0
    return int(parts[1])
 
 
def next_timer_run(unit: str) -> str:
    """Следующий запуск таймера (и OnCalendar, и OnBootSec/OnUnitActiveSec)."""
    import time
    from datetime import timedelta
    try:
        iface = "org.freedesktop.systemd1.Timer"
        real = _busctl_u64(unit, iface, "NextElapseUSecRealtime")
        if real > 0:
            return datetime.fromtimestamp(real / 1e6).strftime("%Y-%m-%d %H:%M")
        mono = _busctl_u64(unit, iface, "NextElapseUSecMonotonic")
        if mono > 0:
            delta = mono / 1e6 - time.monotonic()
            if delta <= 0:
                return "сейчас"
            return (datetime.now() + timedelta(seconds=delta)).strftime("%Y-%m-%d %H:%M")
    except Exception:
        pass
    return ""
 
 
def _timer_dropins() -> list:
    """drop-in'ы cacheclean.timer.d/*.conf в порядке применения systemd (по имени файла)."""
    return sorted(glob.glob(CACHECLEAN_DROPIN_DIR + "/*.conf"))
 
 
def timer_effective(base_text=None) -> dict:
    """Итоговые значения OnBootSec / OnUnitActiveSec с учётом базового юнита и всех drop-in'ов.
    Семантика systemd: пустое значение («OnBootSec=») сбрасывает список, остальные добавляются.
    base_text — подставить текст базового таймера (если его ещё нет на диске)."""
    vals = {"OnBootSec": [], "OnUnitActiveSec": []}
    texts = [read_file(CACHECLEAN_TIMER) if base_text is None else base_text]
    texts += [read_file(p) for p in _timer_dropins()]
    for text in texts:
        sec = ""
        for line in text.splitlines():
            s = line.strip()
            if not s or s[0] in "#;":
                continue
            hm = re.fullmatch(r"\[([^\]]+)\]", s)
            if hm:
                sec = hm.group(1)
                continue
            if sec != "Timer" or "=" not in s:
                continue
            k, _, v = s.partition("=")
            k, v = k.strip(), v.strip()
            if k in vals:
                if v == "":
                    vals[k] = []
                else:
                    vals[k].append(v)
    return vals
 
 
def cacheclean_live_info() -> str:
    if not os.path.exists(CACHECLEAN_TIMER):
        return "Таймер ещё не создан"
    if not service_active("cacheclean.timer"):
        return "Таймер неактивен"
    eff = timer_effective()["OnUnitActiveSec"]
    parts = ["Активен"]
    if eff:
        parts.append("интервал " + " + ".join(eff))
    nxt = next_timer_run("cacheclean.timer")
    parts.append(f"следующий запуск: {nxt}" if nxt else "время следующего запуска неизвестно")
    drop = [os.path.basename(p) for p in _timer_dropins()]
    if drop:
        parts.append("drop-in: " + ", ".join(drop))
    return " · ".join(parts)
 
 
def _read_current_interval() -> str:
    """Текущий интервал с учётом drop-in'ов; если он неоднозначен — последнее значение."""
    vals = timer_effective()["OnUnitActiveSec"]
    return vals[-1] if vals else "30min"
