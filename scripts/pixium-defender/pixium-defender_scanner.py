"""Проверка одного файла и запущенных процессов: чтение с диска, оценка угрозы, белый список."""
import hashlib
import os
import re
import stat
from collections import OrderedDict

from pixium_defender_config import ALLOW, APP_DIR, APP_MODULES, LAUNCHER
from pixium_defender_utils import load_json, log, sha256_file
from pixium_defender_rules import SCRIPT_EXT, RC_NAMES, EXEC_EXT, TEMP_DIRS
from pixium_defender_engine import analyze, level_of


def _own_hashes():
    """Хеши файлов самой программы: они содержат сигнатуры и не должны вызывать тревогу."""
    out = set()
    for p in [LAUNCHER] + [os.path.join(APP_DIR, m) for m in APP_MODULES]:
        try:
            out.add(sha256_file(os.path.realpath(p)))
        except OSError:
            pass
    return out


SELF_HASHES = _own_hashes()


def path_allowed(path):
    """«Это безопасно» запоминается и по пути — но только для обычных данных (не программ и не скриптов).
    Так файл, который постоянно меняется (например, история буфера обмена), не вызывает тревогу снова."""
    if path.startswith("/etc/") or path not in set(load_json(ALLOW, {}).values()):
        return False
    low = os.path.basename(path).lower()
    if os.path.splitext(low)[1] in SCRIPT_EXT or low in RC_NAMES or EXEC_EXT.search(low) \
            or any(s in path for s in ("/autostart/", "/cron", "/systemd/user/")):
        return False
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o111:
                return False
            head = f.read(8)
    except OSError:
        return False
    return not head.startswith((b"\x7fELF", b"MZ", b"#!", b"%PDF", b"PK"))


def scan_file(path, cfg):
    """None — чисто; dict — находка; False — файл не удалось прочитать."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return False
    try:
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode):
                return None
            data = f.read(cfg["limit"])
            # у больших программ и PDF дополнительно читаем хвост
            if st.st_size > len(data):
                if data.startswith((b"\x7fELF", b"MZ", b"%PDF")):
                    f.seek(max(len(data), st.st_size - (1 << 20)))
                    data += f.read(1 << 20)
            hits = analyze(data, path, cfg, path, st.st_mode, fobj=f, size=st.st_size)
    except OSError:
        return False
    except Exception as e:  # повреждённый файл не должен ронять защиту
        log("scan error %s: %r" % (path, e))
        return False
    if not hits:
        return None
    hits.sort(key=lambda h: -h[0])
    keys = list(OrderedDict((h[1], h[2]) for h in reversed(hits)).items())[::-1]
    score = min(100, hits[0][0] + min(20, 8 * (len(keys) - 1)))
    # системные файлы из пакетов: сообщаем только о серьёзном
    if st.st_uid == 0 and path.startswith(("/usr/", "/bin/", "/sbin/", "/lib", "/snap/", "/boot/")) and score < 90:
        return None
    if not level_of(score):
        return None
    try:
        digest = sha256_file(path)
    except OSError:
        return False
    if digest in SELF_HASHES or digest in load_json(ALLOW, {}) or path_allowed(path):
        return None
    return dict(kind="file", path=path, level=level_of(score), reasons=keys[:4], sha=digest)


def check_processes():
    """Ищет подозрительные процессы (запуск из /tmp, майнеры, reverse shell) и непустой /etc/ld.so.preload."""
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        p = "/proc/" + pid
        if int(pid) == os.getpid():
            continue
        try:
            if os.stat(p).st_uid != os.getuid() and os.getuid() != 0:
                continue
            exe = os.readlink(p + "/exe")
            with open(p + "/cmdline", "rb") as f:
                cmd = f.read(4096).replace(b"\0", b" ")
            with open(p + "/stat") as f:
                started = f.read().rsplit(")", 1)[1].split()[19]
        except (OSError, IndexError):
            continue
        reasons, score = [], 0
        real = exe.replace(" (deleted)", "")
        if real.startswith(TEMP_DIRS) and not real.startswith("/tmp/.mount_"):
            if exe.endswith(" (deleted)"):
                score, reasons = 75, [("p_deleted", "")]
            else:
                score, reasons = 45, [("p_tmp", "")]
        if re.search(rb"stratum\d?\+(tcp|ssl|tls)://", cmd):
            score, reasons = max(score, 75), reasons + [("miner", "")]
        if re.match(rb"\S*(ba|z|da)?sh\s+-i\b.*/dev/(tcp|udp)/|\S*\bn(c|cat)\s.*-e\s+/(usr/)?bin/", cmd):
            score, reasons = 95, reasons + [("revshell", "")]
        if score:
            found.append(dict(kind="process", path=real, pid=int(pid), started=started, level=level_of(score),
                              reasons=reasons, sha="proc:%s:%s" % (pid, started)))
    try:
        with open("/etc/ld.so.preload", "rb") as f:
            raw = f.read(4096)
        if re.sub(rb"(?m)#.*$", b"", raw).strip():
            digest = hashlib.sha256(raw).hexdigest()
            if digest not in load_json(ALLOW, {}):
                found.append(dict(kind="file", path="/etc/ld.so.preload", level=3, reasons=[("sys_preload", "")], sha=digest))
    except OSError:
        pass
    return found
