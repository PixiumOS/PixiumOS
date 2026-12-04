"""Фоновая защита: слежение за файлами через inotify, очередь проверок, периодический контроль процессов и окна тревог."""
import ctypes
import fcntl
import os
import select
import stat
import struct
import time
from collections import OrderedDict

from pixium_defender_config import HOME, STATE_DIR, PENDING, HEARTBEAT, ALLOW
from pixium_defender_utils import load_json, save_json, log
from pixium_defender_i18n import L, set_lang, default_lang
from pixium_defender_rules import RC_NAMES, QUICK
from pixium_defender_scanner import scan_file, check_processes, path_allowed
from pixium_defender_notify import gui_env, has_display, alert_process, notify
from pixium_defender_fs import SKIP_NAMES, SKIP_PATHS, hot_dirs, removable_roots, walk

# Незавершённые загрузки браузеров не проверяем
PARTIAL = (".part", ".crdownload", ".partial", ".opdownload")

# Флаги inotify (linux/inotify.h)
IN_ATTRIB, IN_CLOSE_WRITE, IN_MOVED_TO, IN_CREATE = 0x4, 0x8, 0x80, 0x100
IN_Q_OVERFLOW, IN_IGNORED, IN_ISDIR = 0x4000, 0x8000, 0x40000000
IN_ONLYDIR, IN_DONT_FOLLOW = 0x01000000, 0x02000000


class Daemon:
    """Главный цикл фоновой защиты.
    Новые и изменённые файлы попадают в очередь с небольшой задержкой, проверяются профилем QUICK,
    находки по одной показываются в окнах; нерешённые сохраняются в PENDING и переживают перезапуск."""
    MAX_WATCHES = 40000

    def __init__(self):
        self.libc = ctypes.CDLL(None, use_errno=True)
        self.libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
        self.fd = self.libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.fd < 0:
            raise OSError(ctypes.get_errno(), "inotify_init1")
        self.wd = {}
        self.queue = OrderedDict()           # путь -> когда проверять
        self.alerts = [a for a in load_json(PENDING, []) if isinstance(a, dict)]
        self.seen = {(a.get("path"), a.get("sha")) for a in self.alerts}
        self.window = None
        self.current = None
        self.next_try = 0
        self.notified = set()
        self.mounts = set()

    # ── наблюдение за каталогами ──
    def watch(self, d):
        if len(self.wd) >= self.MAX_WATCHES:
            return
        mask = IN_ATTRIB | IN_CLOSE_WRITE | IN_MOVED_TO | IN_CREATE | IN_ONLYDIR | IN_DONT_FOLLOW
        w = self.libc.inotify_add_watch(self.fd, os.fsencode(d), mask)
        if w >= 0:
            self.wd[w] = d

    def add_tree(self, root, since=None):
        """Ставит наблюдение на всё дерево; если задан since — ставит в очередь файлы, изменённые после него."""
        for d, entries in walk(root):
            self.watch(d)
            if since is not None:
                for e in entries:
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISREG(st.st_mode) and max(st.st_mtime, st.st_ctime) >= since:
                        self.push(e.path, 0)

    def push(self, path, delay=0.7):
        """Ставит файл в очередь проверки; повторное событие откладывает проверку (файл ещё пишется)."""
        if path.endswith(PARTIAL) or any(path.startswith(s + "/") for s in SKIP_PATHS):
            return
        self.queue[path] = time.time() + delay
        self.queue.move_to_end(path)

    # ── находки и окна ──
    def report(self, f):
        key = (f["path"], f["sha"])
        if key in self.seen:
            return
        self.seen.add(key)
        self.alerts.append(f)
        self.alerts.sort(key=lambda a: -a["level"])
        log("FOUND level %d: %s [%s]" % (f["level"], f["path"], ",".join(r[0] for r in f["reasons"])))
        self.persist()

    def persist(self):
        items = ([self.current] if self.current else []) + self.alerts
        try:
            save_json(PENDING, items[:200])
        except OSError as e:
            log("cannot save queue: %s" % e)

    def pump_windows(self):
        """Показывает находки по одной: ждёт закрытия текущего окна, затем открывает следующее."""
        if self.window is not None:
            rc = self.window.poll()
            if rc is None:
                return
            if rc == 3 or rc < 0 or rc == 1:   # окно не открылось — повторим позже
                self.alerts.insert(0, self.current)
                self.next_try = time.time() + 20
            self.window = self.current = None
            self.persist()
        if not self.alerts or time.time() < self.next_try:
            return
        set_lang(default_lang())
        f = self.alerts[0]
        if f["kind"] == "file" and not os.path.lexists(f["path"]):
            self.alerts.pop(0)
            self.seen.discard((f["path"], f["sha"]))
            self.persist()
            return
        if f["kind"] == "file" and (f["sha"] in load_json(ALLOW, {}) or path_allowed(f["path"])):
            self.alerts.pop(0)         # уже отмечено как безопасное — не показываем
            self.persist()
            return
        env = gui_env()
        if (f["path"], f["sha"]) not in self.notified:
            self.notified.add((f["path"], f["sha"]))
            notify(env, f)
        if not has_display(env):
            self.next_try = time.time() + 20
            return
        self.current = self.alerts.pop(0)
        self.window = alert_process(self.current, env, 1, 1 + len(self.alerts))

    def read_events(self):
        """Разбирает события inotify: новые каталоги берутся под наблюдение, файлы — в очередь."""
        try:
            buf = os.read(self.fd, 65536)
        except BlockingIOError:
            return
        pos = 0
        while pos + 16 <= len(buf):
            w, mask, _, n = struct.unpack_from("iIII", buf, pos)
            name = os.fsdecode(buf[pos + 16:pos + 16 + n].rstrip(b"\0"))
            pos += 16 + n
            if mask & IN_Q_OVERFLOW:
                for d in hot_dirs():
                    self.add_tree(d, time.time() - 120)
                continue
            if mask & IN_IGNORED:
                self.wd.pop(w, None)
                continue
            d = self.wd.get(w)
            if not d or not name:
                continue
            path = os.path.join(d, name)
            if mask & IN_ISDIR:
                if mask & (IN_CREATE | IN_MOVED_TO) and name not in SKIP_NAMES:
                    self.add_tree(path, 0)
            elif mask & (IN_CLOSE_WRITE | IN_MOVED_TO | IN_ATTRIB):
                self.push(path)

    # ── главный цикл ──
    def run(self):
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
        lock = open(os.path.join(STATE_DIR, "daemon.lock"), "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print(L("Защита уже работает.", "Захист уже працює.", "Protection is already running."))
            return 0
        try:
            os.nice(10)
        except OSError:
            pass
        # что изменилось, пока защита была выключена (по последнему heartbeat)
        try:
            last = float(open(HEARTBEAT).read())
        except (OSError, ValueError):
            last = None
        started = time.time()
        since = last - 60 if last else None
        # сначала самые опасные места
        for d in hot_dirs():
            self.add_tree(d, since if since is not None else 0)
        self.mounts = set(removable_roots())
        for d in self.mounts:
            self.add_tree(d, since)
        for d in ("/tmp", "/var/tmp", "/dev/shm"):
            self.add_tree(d, since)
        self.add_tree(HOME, since)
        for n in RC_NAMES:
            p = os.path.join(HOME, n)
            if os.path.isfile(p):
                self.push(p, 0)
        log("protection started, watching %d folders" % len(self.wd))
        t_beat = t_proc = t_mount = 0
        while True:
            now = time.time()
            timeout = 0 if self.queue and next(iter(self.queue.values())) <= now else 1.0
            if select.select([self.fd], [], [], timeout)[0]:
                self.read_events()
            now = time.time()
            # не больше 20 файлов за итерацию
            for _ in range(20):
                if not self.queue:
                    break
                path, due = next(iter(self.queue.items()))
                if due > now:
                    break
                del self.queue[path]
                r = scan_file(path, QUICK)
                if r:
                    self.report(r)
                time.sleep(0.002)  # не мешаем остальным программам
            if now - t_proc > 60:
                t_proc = now
                for f in check_processes():
                    self.report(f)
            if now - t_mount > 10:
                t_mount = now
                cur = set(removable_roots())
                for d in cur - self.mounts:
                    self.add_tree(d, 0)
                self.mounts = cur
            if now - t_beat > 30 and not self.queue:
                t_beat = now
                try:
                    with open(HEARTBEAT, "w") as f:
                        f.write(str(max(started, now - 5)))
                except OSError:
                    pass
            self.pump_windows()
