"""EarlyOOM: состояние службы, разбор и сборка EARLYOOM_ARGS."""
import re
import shlex
import subprocess

from pixeltweak_system import service_active
from pixeltweak_utils import have, read_file


DEFAULT_AVOID = r"(^|/)(chrome|firefox)$"


def earlyoom_live_info() -> str:
    if not have("earlyoom"):
        return "earlyoom не установлен (sudo apt install earlyoom)"
    if service_active("earlyoom.service"):
        pid = ""
        try:
            r = subprocess.run(
                ["systemctl", "show", "earlyoom.service", "-p", "MainPID", "--value"],
                capture_output=True, text=True, timeout=2,
            )
            pid = r.stdout.strip()
        except Exception:
            pass
        if pid and pid != "0":
            cmdline = read_file(f"/proc/{pid}/cmdline", "").replace("\x00", " ").strip()
            args_str = " ".join(cmdline.split()[1:]) if cmdline else ""
            return f"Служба активна · PID {pid}" + (f" · {args_str}" if args_str else "")
        return "Служба активна"
    return "Служба остановлена"
 
 
def parse_earlyoom(existing: str):
    """-m / -S возвращаем как «сырые» строки (например '5,2'), чтобы не терять хвост."""
    m = re.search(r'^\s*EARLYOOM_ARGS=(["\']?)(.*?)\1\s*$', existing, re.M)
    inner = m.group(2) if m else ""
    try:
        toks = shlex.split(inner)
    except ValueError:
        toks = inner.split()
    mem, swap, avoid, extra = "10", "10", None, []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t in ("-m", "-S", "--avoid") and i + 1 < len(toks):
            val = toks[i + 1]
            i += 2
            if t == "--avoid":
                avoid = val
            elif t == "-m":
                mem = val
            else:
                swap = val
            continue
        if t.startswith("--avoid="):
            avoid = t[len("--avoid="):]
            i += 1
            continue
        extra.append(t)
        i += 1
    return mem, swap, avoid, extra
 
 
def split_num(raw: str, default: int = 10):
    """'5,2' → (5, ',2')."""
    m = re.match(r"(\d+)(.*)$", raw)
    return (int(m.group(1)), m.group(2)) if m else (default, "")
 
 
def join_num(new: int, tail: str) -> str:
    """Возвращает исходный хвост; kill-порог не больше нового основного."""
    km = re.fullmatch(r",(\d+)", tail)
    if km:
        return f"{new},{min(int(km.group(1)), new)}"
    return f"{new}{tail}"
