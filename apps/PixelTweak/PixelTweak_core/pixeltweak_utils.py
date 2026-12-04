"""
Мелкие системные утилиты: чтение файлов, проверка наличия команд, состояние systemd-юнитов.
"""
import shutil
import subprocess


def read_file(path: str, default: str = "") -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return default


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def service_active(name: str) -> bool:
    try:
        return subprocess.run(
            ["systemctl", "is-active", "--quiet", name],
            timeout=2,
        ).returncode == 0
    except Exception:
        return False


def service_masked(name: str) -> bool:
    try:
        r = subprocess.run(
            ["systemctl", "is-enabled", name],
            capture_output=True, text=True, timeout=2,
        )
        return "masked" in r.stdout
    except Exception:
        return False
