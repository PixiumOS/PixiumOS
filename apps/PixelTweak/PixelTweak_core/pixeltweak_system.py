"""Запросы состояния служб через systemctl (без прав root)."""
import subprocess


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
