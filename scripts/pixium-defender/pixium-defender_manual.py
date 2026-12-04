"""Ручное сканирование из терминала: сбор файлов, оценка времени, параллельная проверка, отчёт и окна."""
import multiprocessing
import os
import random
import signal
import stat
import sys
import time

from pixium_defender_config import HOME
from pixium_defender_utils import clean, log
from pixium_defender_i18n import L, tx
from pixium_defender_rules import RC_NAMES, QUICK, FULL
from pixium_defender_scanner import scan_file, check_processes
from pixium_defender_notify import gui_env, has_display, alert_process
from pixium_defender_fs import SKIP_NAMES, SKIP_PATHS, hot_dirs, removable_roots

# Сетевые и служебные файловые системы при полном сканировании пропускаются
NET_FS = {"nfs", "nfs4", "cifs", "smb3", "smbfs", "fuse.sshfs", "fuse.rclone", "davfs", "fuse.gvfsd-fuse",
          "9p", "ceph", "glusterfs", "afs", "fuse.s3fs"}
PSEUDO_FS = {"proc", "sysfs", "devtmpfs", "devpts", "cgroup", "cgroup2", "squashfs", "debugfs", "tracefs",
             "securityfs", "pstore", "bpf", "configfs", "fusectl", "mqueue", "hugetlbfs", "autofs", "overlay_skip",
             "fuse.portal", "binfmt_misc", "efivarfs"}


def excluded_mounts():
    """Точки монтирования, которые не обходим при полном сканировании."""
    out = {"/proc", "/sys", "/dev/pts", "/snap", "/timeshift", "/var/lib/docker", "/var/lib/flatpak/repo"}
    try:
        with open("/proc/mounts") as f:
            for line in f:
                _, mnt, fs = line.split()[:3]
                if fs in NET_FS | PSEUDO_FS and mnt != "/":
                    out.add(mnt.replace("\\040", " "))
    except OSError:
        pass
    return out


def fmt_time(sec):
    sec = int(max(0, sec))
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    if h:
        return L("%d ч %02d мин", "%d год %02d хв", "%d h %02d min") % (h, m)
    if m:
        return L("%d мин %02d с", "%d хв %02d с", "%d min %02d s") % (m, s)
    return L("%d с", "%d с", "%d s") % s


def collect(full, extra_roots=None):
    """Собирает список (путь, вес) для проверки и число недоступных каталогов.
    Вес ≈ объём читаемых данных — по нему считаются прогресс и оставшееся время."""
    files, seen, denied = [], set(), 0
    tty = sys.stdout.isatty()

    def consider(path, st, cfg):
        key = (st.st_dev, st.st_ino)
        if stat.S_ISREG(st.st_mode) and key not in seen and st.st_size:
            seen.add(key)
            files.append((path, min(st.st_size, cfg["limit"]) + 40000))
            if tty and len(files) % 2000 == 0:
                print("\r\033[K" + L("Подсчёт файлов: %d", "Підрахунок файлів: %d", "Counting files: %d") % len(files), end="", flush=True)

    def add_root(root, cfg, depth=40, recent=None, skip=False, exclude=()):
        nonlocal denied
        if os.path.isfile(root):
            consider(root, os.lstat(root), cfg) if not os.path.islink(root) else None
            return
        if not os.access(root, os.R_OK | os.X_OK):
            denied += os.path.isdir(root)
            return
        stack = [(root, 0)]
        while stack:
            d, lv = stack.pop()
            try:
                it = list(os.scandir(d))
            except OSError:
                denied += 1
                continue
            for e in it:
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if lv < depth and e.path not in exclude and e.path not in SKIP_PATHS and not (skip and e.name in SKIP_NAMES):
                        stack.append((e.path, lv + 1))
                elif recent is None or max(st.st_mtime, st.st_ctime) > recent or (recent and st.st_mode & 0o111):
                    consider(e.path, st, cfg)

    if extra_roots is not None:
        for r in extra_roots:
            add_root(os.path.abspath(r), FULL)
    elif full:
        add_root("/", FULL, 60, exclude=excluded_mounts())
    else:
        # быстрая проверка: рискованные места, временные папки, флешки, автозапуск системы, недавние файлы в HOME
        for d in hot_dirs():
            add_root(d, QUICK, 6, skip=True)
        for d in ("/tmp", "/var/tmp", "/dev/shm"):
            add_root(d, QUICK, 6, skip=True)
        for d in removable_roots():
            add_root(d, QUICK, 4, skip=True)
        for d in ("/etc/cron.d", "/etc/cron.hourly", "/etc/cron.daily", "/etc/systemd/system", "/etc/xdg/autostart",
                  "/etc/profile.d", "/usr/local/bin", "/usr/local/sbin"):
            add_root(d, QUICK, 3)
        for n in sorted(RC_NAMES):
            p = os.path.join(HOME, n)
            if os.path.isfile(p):
                add_root(p, QUICK)
        add_root(HOME, QUICK, 6, recent=time.time() - 30 * 86400, skip=True)
    if tty:
        print("\r\033[K", end="")
    return files, denied


# ── рабочие процессы пула ──
_JOB_CFG = QUICK


def _worker_init(cfg):
    global _JOB_CFG
    _JOB_CFG = cfg
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _worker(item):
    return item, scan_file(item[0], _JOB_CFG)


def manual_scan(full, roots=None, gui=True):
    """Быстрое / полное сканирование или проверка заданных путей.
    Код возврата: 0 — чисто, 2 — есть находки, 130 — прервано без находок."""
    cfg = FULL if (full or roots is not None) else QUICK
    title = L("ПОЛНОЕ СКАНИРОВАНИЕ", "ПОВНЕ СКАНУВАННЯ", "FULL SCAN") if full else \
        L("ПРОВЕРКА", "ПЕРЕВІРКА", "CHECK") if roots is not None else \
        L("БЫСТРОЕ СКАНИРОВАНИЕ", "ШВИДКЕ СКАНУВАННЯ", "QUICK SCAN")
    color = sys.stdout.isatty()

    def paint(code, s):
        return "\033[%sm%s\033[0m" % (code, s) if color else s

    print(paint("1;35", "▓▒░ PIXIUM DEFENDER ░▒▓  " + title))
    try:
        os.nice(10 if full else 5)
    except OSError:
        pass
    t0 = time.time()
    files, denied = collect(full, roots)
    total = sum(w for _, w in files)
    workers = max(1, min(8, (os.cpu_count() or 2) - 1))
    print(L("Файлов к проверке: %d (%.1f ГБ читаемых данных)", "Файлів до перевірки: %d (%.1f ГБ даних)",
            "Files to scan: %d (%.1f GB to read)") % (len(files), total / 1e9))
    # оценка времени по небольшой случайной выборке
    if not files:
        estimate = 0
    else:
        sample = random.sample(files, min(len(files), 120))
        s0, done = time.time(), 0
        for path, weight in sample:
            scan_file(path, cfg)
            done += weight
            if time.time() - s0 > (6 if full else 1.5):
                break
        estimate = total / max(1.0, done / max(0.001, time.time() - s0)) / (workers * 0.8 if workers > 1 else 1)
    if full:
        print(paint("1;33", L("⏳ Примерное время: %s (уточняется по ходу). Остановить: Ctrl+C",
                              "⏳ Орієнтовний час: %s (уточнюється в процесі). Зупинити: Ctrl+C",
                              "⏳ Estimated time: %s (refined while running). Stop: Ctrl+C")
                    % fmt_time(estimate * 1.15 + 1)))

    # основной проход (параллельно, если файлов много)
    found, unreadable, done, count = [], 0, 0, 0
    found += check_processes() if roots is None else []
    last = 0
    s0 = time.time()
    pool = None
    interrupted = False
    try:
        if workers > 1 and len(files) > 64:
            pool = multiprocessing.get_context("fork").Pool(workers, _worker_init, (cfg,), maxtasksperchild=2000)
            results = pool.imap_unordered(_worker, files, chunksize=4)
        else:
            results = ((i, scan_file(i[0], cfg)) for i in files)
        for (path, weight), r in results:
            done += weight
            count += 1
            if r is False:
                unreadable += 1
            elif r:
                found.append(r)
                if color:
                    print("\r\033[K", end="")
                print(paint("1;31" if r["level"] >= 3 else "1;33",
                            "‼ %s: %s" % (tx("lv%d" % r["level"]), clean(r["path"]))), flush=True)
            now = time.time()
            if color and (now - last > 0.3 or count == len(files)):
                last = now
                part = done / max(1, total)
                left = (now - s0) / max(1e-6, part) * (1 - part)
                eta = fmt_time(left) if now - s0 > 3 else "…"
                bar = "█" * int(part * 24) + "░" * (24 - int(part * 24))
                print("\r\033[K%s %3d%%  %d/%d  %s %s" % (bar, part * 100, count, len(files),
                      L("осталось", "залишилось", "left"), eta), end="", flush=True)
    except KeyboardInterrupt:
        interrupted = True
    finally:
        if pool:
            pool.terminate()
            pool.join()
    if color:
        print("\r\033[K", end="")

    # отчёт
    found.sort(key=lambda f: -f["level"])
    if interrupted:
        print(paint("1;33", L("Сканирование прервано.", "Сканування перервано.", "Scan interrupted.")))
    print("─" * 56)
    print(L("Проверено: %d   Время: %s   Не прочитано: %d", "Перевірено: %d   Час: %s   Не прочитано: %d",
            "Scanned: %d   Time: %s   Unreadable: %d") % (count - unreadable, fmt_time(time.time() - t0), unreadable + denied))
    if not found:
        print(paint("1;32", L("✓ Угроз не обнаружено в проверенных файлах.", "✓ Загроз у перевірених файлах не виявлено.",
                              "✓ No threats found in the scanned files.")))
        return 130 if interrupted else 0
    print(paint("1;31", L("Найдено: %d", "Знайдено: %d", "Found: %d") % len(found)))
    for f in found:
        print("  [%d/4] %s" % (f["level"], clean(f["path"])))
        for key, inner in f["reasons"]:
            print("        • " + tx(key) + (" (%s)" % clean(inner) if inner else ""))
    log("manual scan: %d found" % len(found))

    # окна предупреждений по очереди
    if gui:
        env = gui_env()
        if has_display(env):
            print(L("Открываю окна предупреждений…", "Відкриваю вікна попереджень…", "Opening warning windows…"))
            for i, f in enumerate(found, 1):
                try:
                    rc = alert_process(f, env, i, len(found)).wait()
                except KeyboardInterrupt:
                    break
                if rc == 10:
                    break
                if rc == 3:
                    gui = False
                    break
        else:
            gui = False
    if not gui:
        print(L("Файлы не изменялись.", "Файли не змінювалися.", "No files were modified."))
    return 2
