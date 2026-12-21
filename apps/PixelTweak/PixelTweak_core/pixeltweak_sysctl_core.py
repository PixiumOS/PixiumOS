"""Ядро: список параметров vm.* и чтение их значений."""
import re

from pixeltweak_config import SYSCTL_CONF
from pixeltweak_utils import read_file


# (ключ, минимум, максимум, шаг, значение по умолчанию)
SYSCTL_PARAMS = [
    ("vm.swappiness",             0, 200, 1, 60),
    ("vm.vfs_cache_pressure",     0, 500, 1, 100),
    ("vm.dirty_ratio",            0, 100, 1, 20),
    ("vm.dirty_background_ratio", 0, 100, 1, 10),
]


def _read_proc(key: str) -> str:
    return read_file(f"/proc/sys/{key.replace('.', '/')}", "").strip()
 
 
# Параметры, уже записанные в файл PixelTweak.
def sysctl_managed() -> dict:
    res = {}
    for line in read_file(SYSCTL_CONF).splitlines():
        m = re.match(r"^\s*(vm\.\w+)\s*=\s*(\d+)", line)
        if m:
            res[m.group(1)] = int(m.group(2))
    return res
