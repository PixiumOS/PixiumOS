"""
Исходный код root-помощника /usr/libexec/pixeltweak-helper (хранится строкой).
Помощник выполняется от root через pkexec и умеет ТОЛЬКО заранее разрешённые операции:
белый список файлов (с валидацией содержимого), команд systemctl/sysctl и юнитов.
"""

HELPER_SRC = r'''#!/usr/bin/python3
# PixelTweak root helper. Выполняет ТОЛЬКО операции из белого списка.
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

BACKUP_ROOT = "/var/lib/pixeltweak/backups"
KEEP = 10
HELPER_SELF = "/usr/libexec/pixeltweak-helper"
CPU_APPLY = "/usr/libexec/pixeltweak-cpu-apply"
CPU_ORIG = "/etc/pixeltweak/cpu.orig.conf"
CPU_UNIT_FILE = "/etc/systemd/system/pixeltweak-cpu.service"
CACHE_SH = "/usr/share/cacheclean/cacheclean.sh"
POLICY_FILE = "/usr/share/polkit-1/actions/io.github.pixeltweak.policy"
SYSCTL_CONF = "/etc/sysctl.d/99-pixeltweak.conf"
SYSCTL_KEY = r"vm\.(swappiness|vfs_cache_pressure|dirty_ratio|dirty_background_ratio)"

# Допустимые интервалы таймера cacheclean
INTERVALS = "15min|30min|1h|3h|6h|12h|24h"
# drop-in'ы таймера: /etc/systemd/system/cacheclean.timer.d/<имя>.conf (без подкаталогов и «..»)
CACHE_DROPIN_RE = re.compile(
    r"/etc/systemd/system/cacheclean\.timer\.d/[A-Za-z0-9_-][A-Za-z0-9_.-]*\.conf"
)

FILES = {
    "/etc/systemd/zram-generator.conf": "zram",
    SYSCTL_CONF: "sysctl",
    "/etc/default/earlyoom": "earlyoom",
    "/etc/gamemode.ini": "gamemode",
    "/etc/pixeltweak/cpu.conf": "cpuconf",
    CPU_ORIG: "cpuconf",
    CPU_UNIT_FILE: "unit",
    "/etc/systemd/system/cacheclean.service": "unit",
    "/etc/systemd/system/cacheclean.timer": "timer",
}

UNITS = {
    "cacheclean.timer", "cacheclean.service", "earlyoom.service",
    "pixeltweak-cpu.service", "dev-zram0.swap",
    "systemd-zram-setup@zram0.service", "power-profiles-daemon.service",
}

UNIT_LINES = {
    "[Unit]",
    "Description=PixelTweak CPU frequency settings",
    "Description=Clean page cache, dentries and inodes",
    "After=power-profiles-daemon.service tuned.service",
    "[Service]",
    "Type=oneshot",
    "RemainAfterExit=yes",
    "ExecStart=" + CPU_APPLY,
    "ExecStart=" + CACHE_SH,
    "[Install]",
    "WantedBy=multi-user.target",
}

TIMER_LINES = {
    "[Unit]",
    "Description=Periodic cache cleaning",
    "[Timer]",
    "OnBootSec=5min",
    "Unit=cacheclean.service",
    "[Install]",
    "WantedBy=timers.target",
}

GAMEMODE_BAD_KEYS = ("start", "end", "script")


def file_kind(path):
    """Тип разрешённого файла или None. Точные пути + drop-in'ы cacheclean.timer.d/*.conf."""
    if not isinstance(path, str):
        return None
    kind = FILES.get(path)
    if kind is None and CACHE_DROPIN_RE.fullmatch(path):
        kind = "timer_dropin"
    return kind


def valid(kind, text):
    if not isinstance(text, str) or len(text) > 65536 or "\0" in text:
        return False
    lines = text.splitlines()
    if kind == "sysctl":
        return all(re.fullmatch(r"\s*|#.*|" + SYSCTL_KEY + r" = \d{1,4}", l) for l in lines)
    if kind == "cpuconf":
        return all(re.fullmatch(r"\s*|#.*|GOVERNOR=[a-z_]+|MIN_KHZ=\d+|MAX_KHZ=\d+", l) for l in lines)
    if kind == "unit":
        return all(not l.strip() or l.strip() in UNIT_LINES for l in lines)
    if kind == "timer":
        for l in lines:
            s = l.strip()
            if not s or s in TIMER_LINES:
                continue
            if re.fullmatch(r"OnUnitActiveSec=(" + INTERVALS + r")", s):
                continue
            return False
        return True
    if kind == "timer_dropin":
        # drop-in таймера: только [Timer], сбросы (пустое значение) и допустимые интервалы
        for l in lines:
            s = l.strip()
            if not s or s.startswith("#") or s == "[Timer]":
                continue
            if re.fullmatch(r"OnBootSec=(5min)?", s):
                continue
            if re.fullmatch(r"OnUnitActiveSec=(" + INTERVALS + r")?", s):
                continue
            return False
        return True
    if kind == "zram":
        for l in lines:
            s = l.strip()
            if not s or s.startswith(("#", ";")):
                continue
            if re.fullmatch(r"\[zram\d+\]", s):
                continue
            if re.fullmatch(
                r"(zram-size|compression-algorithm|swap-priority|host-memory-limit|fs-type)"
                r"\s*=\s*[A-Za-z0-9_.,()+*/%^= -]+", s
            ):
                continue
            return False
        return True
    if kind == "gamemode":
        # Разрешён заголовок [custom] (он есть в стандартном примере), но ключи
        # start/end/script и любые ключи внутри [custom] (там запускаются команды) — нет.
        sec = ""
        for l in lines:
            s = l.strip()
            if not s or s.startswith((";", "#")):
                continue
            m = re.fullmatch(r"\[([A-Za-z0-9_.-]+)\]", s)
            if m:
                sec = m.group(1).lower()
                continue
            km = re.fullmatch(r"([A-Za-z0-9_-]+)\s*=\s*([^\x00-\x1f`$\\]*)", s)
            if not km or not sec:
                return False
            if sec == "custom" or km.group(1).lower() in GAMEMODE_BAD_KEYS:
                return False
        return True
    if kind == "earlyoom":
        # Только EARLYOOM_ARGS (файл читается systemd как EnvironmentFile, другие
        # переменные вроде LD_PRELOAD недопустимы) и без -N / -P (запуск скриптов).
        for l in lines:
            s = l.strip()
            if not s or s.startswith("#"):
                continue
            m = re.fullmatch(r"""EARLYOOM_ARGS=(?:"([^"\\`]*)"|([^"'\\`\s]*))""", s)
            if not m:
                return False
            body = m.group(1) if m.group(1) is not None else m.group(2)
            if "$(" in body or "${" in body:
                return False
            try:
                toks = shlex.split(body)
            except ValueError:
                return False
            for t in toks:
                if t.startswith("-") and not t.startswith("--") and re.search(r"[NP]", t):
                    return False
        return True
    return False


def cmd_allowed(cmd):
    if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd):
        return False
    if cmd == ["systemctl", "daemon-reload"]:
        return True
    if cmd[0] == "systemctl" and len(cmd) >= 3 and cmd[1] in (
        "enable", "disable", "start", "stop", "restart", "mask", "unmask"
    ):
        flags = [x for x in cmd[2:] if x.startswith("-")]
        units = [x for x in cmd[2:] if not x.startswith("-")]
        return all(f == "--now" for f in flags) and bool(units) and all(u in UNITS for u in units)
    if cmd in (["sysctl", "-p", SYSCTL_CONF], ["sysctl", "--system"]):
        return True
    if len(cmd) == 3 and cmd[:2] == ["sysctl", "-w"]:
        return re.fullmatch(SYSCTL_KEY + r"=\d{1,4}", cmd[2]) is not None
    return cmd in ([CPU_APPLY], [CPU_APPLY, CPU_ORIG], [CPU_APPLY, "--reset"], [CACHE_SH])


def bdir(path):
    return os.path.join(BACKUP_ROOT, path.strip("/").replace("/", "__"))


def make_backup(path):
    d = bdir(path)
    os.makedirs(d, exist_ok=True)
    existed = os.path.exists(path)
    orig = os.path.join(d, "orig")
    none = os.path.join(d, "orig.none")
    if not os.path.exists(orig) and not os.path.exists(none):
        if existed:
            shutil.copy2(path, orig)
        else:
            open(none, "w").close()
    if existed:
        shutil.copy2(path, os.path.join(d, "v-%013d" % int(time.time() * 1000)))
        versions = sorted(x for x in os.listdir(d) if x.startswith("v-"))
        for old in versions[:-KEEP]:
            os.remove(os.path.join(d, old))


def atomic_write(path, content):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".pixeltweak-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def do_write(op):
    path = op["path"]
    kind = file_kind(path)
    if kind is None:
        raise ValueError("путь не разрешён")
    if not valid(kind, op["content"]):
        raise ValueError("содержимое не прошло проверку (тип: %s)" % kind)
    if op.get("only_if_missing") and os.path.exists(path):
        return "уже существует"
    make_backup(path)
    atomic_write(path, op["content"])
    return ""


def do_restore(op):
    path = op["path"]
    if file_kind(path) is None:
        raise ValueError("путь не разрешён")
    d = bdir(path)
    mode = op.get("mode")
    if mode == "last":
        versions = sorted(x for x in os.listdir(d) if x.startswith("v-")) if os.path.isdir(d) else []
        if not versions:
            raise ValueError("нет сохранённых версий")
        source = os.path.join(d, versions[-1])
        with open(source, "r", encoding="utf-8") as fh:
            text = fh.read()
        make_backup(path)
        atomic_write(path, text)
        return "восстановлена предыдущая версия"
    if mode == "orig":
        orig = os.path.join(d, "orig")
        if os.path.exists(orig):
            with open(orig, "r", encoding="utf-8") as fh:
                text = fh.read()
            make_backup(path)
            atomic_write(path, text)
            return "восстановлена исходная версия"
        if os.path.exists(os.path.join(d, "orig.none")):
            if os.path.exists(path):
                make_backup(path)
                os.remove(path)
            return "файла изначально не было — удалён"
        raise ValueError("исходной версии нет (программа ещё не меняла этот файл)")
    raise ValueError("неизвестный режим")


def do_remove(op):
    path = op["path"]
    if file_kind(path) is None:
        raise ValueError("путь не разрешён")
    if not os.path.exists(path):
        return "файла нет"
    make_backup(path)
    os.remove(path)
    return ""


def do_cmd(op):
    cmd = op["cmd"]
    if not cmd_allowed(cmd):
        raise ValueError("команда не разрешена")
    timeout = min(int(op.get("timeout", 60)), 300)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError("таймаут %d с (команда прервана)" % timeout)
    if r.returncode != 0:
        out = (r.stderr or r.stdout).strip().replace("\n", " ")[:300]
        raise ValueError(out or "код выхода %d" % r.returncode)
    return ""


def do_uninstall():
    # Скрипт применения CPU нужен сервису pixeltweak-cpu.service — пока сервис есть, не трогаем.
    paths = [POLICY_FILE, HELPER_SELF]
    if not os.path.exists(CPU_UNIT_FILE):
        paths.insert(1, CPU_APPLY)
    for p in paths:
        if os.path.exists(p):
            os.remove(p)
    return "помощник и polkit-правило удалены (настройки, сервисы и бэкапы не тронуты)"


def describe(op):
    kind = op.get("op")
    if kind == "write":
        return "запись " + str(op.get("path"))
    if kind == "restore":
        return "восстановление %s (%s)" % (op.get("path"), op.get("mode"))
    if kind == "remove":
        return "удаление " + str(op.get("path"))
    if kind == "cmd":
        return " ".join(str(x) for x in op.get("cmd", []))
    if kind == "uninstall_helper":
        return "удаление системного помощника"
    return "неизвестная операция"


def run_ops(ops):
    results = []
    failed = False
    for op in ops:
        entry = {"step": describe(op), "ok": True, "msg": "", "skipped": False}
        try:
            if op.get("requires_prev") and failed:
                entry.update(ok=False, skipped=True, msg="пропущено: предыдущий шаг не удался")
            elif op.get("if_exists") and not os.path.exists(op["if_exists"]):
                entry.update(skipped=True, msg="пропущено: нет " + op["if_exists"])
            elif op.get("if_missing") and os.path.exists(op["if_missing"]):
                entry.update(skipped=True, msg="пропущено: есть " + op["if_missing"])
            else:
                kind = op.get("op")
                if kind == "write":
                    entry["msg"] = do_write(op)
                elif kind == "restore":
                    entry["msg"] = do_restore(op)
                elif kind == "remove":
                    entry["msg"] = do_remove(op)
                elif kind == "cmd":
                    entry["msg"] = do_cmd(op)
                elif kind == "uninstall_helper":
                    entry["msg"] = do_uninstall()
                else:
                    raise ValueError("неизвестная операция")
        except Exception as e:
            if op.get("ignore"):
                entry.update(ok=True, msg="ошибка проигнорирована: " + str(e))
            else:
                entry.update(ok=False, msg=str(e))
        if not entry["ok"]:
            failed = True
        results.append(entry)
    return results


def main():
    if os.geteuid() != 0:
        print(json.dumps([{"step": "helper", "ok": False, "msg": "нужны права root", "skipped": False}], ensure_ascii=False))
        return 0
    try:
        ops = json.loads(sys.stdin.read(1000000))["ops"]
    except Exception as e:
        print(json.dumps([{"step": "разбор задания", "ok": False, "msg": str(e), "skipped": False}], ensure_ascii=False))
        return 0
    print(json.dumps(run_ops(ops), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''
