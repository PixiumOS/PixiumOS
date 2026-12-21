"""ZRAM: чтение состояния системы."""
import os
import re

from pixeltweak_utils import have, read_file


# Значение из /proc/meminfo, КиБ.
def _meminfo(key: str) -> int:
    m = re.search(rf"^{key}:\s+(\d+)", read_file("/proc/meminfo"), re.M)
    return int(m.group(1)) if m else 0
 
 
def zram_swap_info():
    """(zram-swap включён?, занято KiB)."""
    for line in read_file("/proc/swaps").splitlines()[1:]:
        p = line.split()
        if len(p) >= 4 and "/zram" in p[0]:
            try:
                return True, int(p[3])
            except ValueError:
                return True, 0
    return False, 0


def zram_algos(current: str):
    """Алгоритмы из ядра (/sys/block/zram0/comp_algorithm); без zram0 — безопасный минимум."""
    raw = read_file("/sys/block/zram0/comp_algorithm", "").split()
    algos = [a.strip("[]") for a in raw]
    active = next((a.strip("[]") for a in raw if a.startswith("[")), "")
    if not algos:
        algos = ["lzo-rle", "lz4", "zstd", "lzo"]
    if current and current not in algos:
        algos.append(current)
    return algos, active
 
 
def zram_generator_installed() -> bool:
    paths = (
        "/usr/lib/systemd/system-generators/zram-generator",
        "/lib/systemd/system-generators/zram-generator",
        "/usr/lib/systemd/zram-generator",
    )
    return any(os.path.exists(p) for p in paths) or have("zram-generator")
 
 
def zram_live_info() -> str:
    gen = zram_generator_installed()
    active, used = zram_swap_info()
    if active:
        size_mb = 0
        for line in read_file("/proc/swaps").splitlines()[1:]:
            p = line.split()
            if len(p) >= 3 and "/zram" in p[0]:
                try:
                    size_mb = int(p[2]) // 1024
                except ValueError:
                    pass
                break
        _algos, algo = zram_algos("")
        s = f"Swap активен · {size_mb} MB · занято {used // 1024} MB · {algo or '?'}"
        if not gen:
            s += " · управляется не zram-generator (настройки ниже не повлияют)"
        return s
    if os.path.exists("/sys/block/zram0"):
        return "Устройство zram0 есть, но swap не включён"
    if not gen:
        return "ZRAM не активен · не установлен systemd-zram-generator"
    return "ZRAM не активен"
