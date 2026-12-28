"""CPU: чтение sysfs, тексты конфига и systemd-юнита."""
import glob
import os

from pixeltweak_config import CPU_APPLY_PATH, CPU_CONF, PPD_UNIT
from pixeltweak_system import service_active
from pixeltweak_utils import read_file


CPU_GLOB = "/sys/devices/system/cpu/cpu[0-9]*/cpufreq"


def _cpu_dirs() -> list:
    return sorted(glob.glob(CPU_GLOB))
 
 
def _int_file(path: str) -> int:
    try:
        return int(read_file(path, "").strip())
    except ValueError:
        return 0
 
 
def _cpu_limits_mhz():
    """(мин, макс) текущих scaling-лимитов по всем ядрам, МГц."""
    dirs = _cpu_dirs()
    mins = [x for x in (_int_file(f"{d}/scaling_min_freq") // 1000 for d in dirs) if x]
    maxs = [x for x in (_int_file(f"{d}/scaling_max_freq") // 1000 for d in dirs) if x]
    return (min(mins) if mins else 0), (max(maxs) if maxs else 0)
 
 
def _cpu_hw_khz():
    """Аппаратный диапазон (объединение по всем ядрам — важно для P/E-ядер), кГц."""
    dirs = _cpu_dirs()
    los = [x for x in (_int_file(f"{d}/cpuinfo_min_freq") for d in dirs) if x]
    his = [x for x in (_int_file(f"{d}/cpuinfo_max_freq") for d in dirs) if x]
    return (min(los) if los else 0), (max(his) if his else 0)
 
 
def _cpu_governors_now() -> set:
    return {read_file(f"{d}/scaling_governor", "").strip() for d in _cpu_dirs()} - {""}
 
 
def cpupower_live_info() -> str:
    dirs = _cpu_dirs()
    if not dirs:
        return "cpufreq недоступен (виртуалка или драйвер без cpufreq)"
    govs = _cpu_governors_now() or {"?"}
    gov = next(iter(govs)) if len(govs) == 1 else "разные: " + ", ".join(sorted(govs))
    mn, mx = _cpu_limits_mhz()
    curs = [_int_file(f"{d}/scaling_cur_freq") // 1000 for d in dirs]
    cur = max(curs) if curs else 0
    s = f"governor: {gov}"
    if mn and mx:
        s += f" · {mn}–{mx} MHz"
    if cur:
        s += f" · сейчас до {cur} MHz"
    if os.path.exists(CPU_CONF):
        s += " · политика PixelTweak включена"
    if service_active(PPD_UNIT):
        s += " · ⚠ power-profiles-daemon активен: смена профиля питания в GNOME может перезаписать governor/частоты"
    return s
 
 
def cpu_conf_text(gov, lo_khz, hi_khz, header="# Managed by PixelTweak") -> str:
    lines = [header]
    if gov:
        lines.append(f"GOVERNOR={gov}")
    lines += [f"MIN_KHZ={lo_khz}", f"MAX_KHZ={hi_khz}"]
    return "\n".join(lines) + "\n"
 
 
CPU_UNIT_TEXT = (
    "[Unit]\n"
    "Description=PixelTweak CPU frequency settings\n"
    "After=power-profiles-daemon.service tuned.service\n\n"
    "[Service]\n"
    "Type=oneshot\n"
    "RemainAfterExit=yes\n"
    f"ExecStart={CPU_APPLY_PATH}\n\n"
    "[Install]\n"
    "WantedBy=multi-user.target\n"
)
 
 
def ppd_installed() -> bool:
    return any(os.path.exists(p) for p in (
        "/usr/lib/systemd/system/power-profiles-daemon.service",
        "/lib/systemd/system/power-profiles-daemon.service",
    ))
