"""Мелкие хелперы без зависимостей от GTK."""
import shutil


def read_file(path: str, default: str = "") -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return default
 
 
def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None
