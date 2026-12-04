"""Точка входа: разбор аргументов командной строки и вызов нужной подсистемы."""
import fcntl
import json
import os
import subprocess
import sys

# >>> bootstrap
# Запуск идёт с python3 -I (папка скрипта не попадает в sys.path) — добавляем её явно.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
# <<< bootstrap

from pixium_defender_config import VERSION, HOME, USER, STATE_DIR, PENDING, LOG, ALLOW
from pixium_defender_utils import load_json, save_json, clean
from pixium_defender_i18n import LANG_INDEX, L, tx, set_lang, save_lang
from pixium_defender_rules import EICAR
from pixium_defender_alert import show_alert
from pixium_defender_daemon import Daemon
from pixium_defender_manual import manual_scan
from pixium_defender_install import install, uninstall, user_systemctl
from pixium_defender_quarantine import quarantine
from pixium_defender_fs import user_dirs

HELP = """▓▒░ PIXIUM DEFENDER %s ░▒▓

  pixium-defender quick scan      quick check of risky places and processes
  pixium-defender full scan       deep scan of the whole disk (with time estimate)
  pixium-defender check PATH      check a file or folder
  pixium-defender status          is background protection running
  pixium-defender log             recent events
  pixium-defender test            create an EICAR test file in "Downloads"
  pixium-defender demo [1-4]      show the warning window of the chosen level (touches nothing)
  pixium-defender quarantine      quarantine: list | restore ID | delete ID
  pixium-defender allow reset     forget all "this is safe" marks
  pixium-defender lang CODE       interface language: ru uk en fr es pt de fi id zh_CN hi ko tr ja
  pixium-defender start | stop    turn protection on / off (no password)
  sudo bash pixium-defender.sh install
  sudo pixium-defender uninstall

  Option --no-gui: terminal output only, no windows.
""" % VERSION


def main(argv):
    """Диспетчер команд. Возвращает код выхода процесса."""
    gui = "--no-gui" not in argv
    argv = [a for a in argv if a != "--no-gui"]
    cmd = argv[0] if argv else "help"
    rest = argv[1:]
    pair = sorted(argv[:2])

    # ── сканирование ──
    if pair == ["quick", "scan"] or argv == ["quick"]:
        return manual_scan(False, gui=gui)
    if pair == ["full", "scan"] or argv == ["full"]:
        return manual_scan(True, gui=gui)
    if cmd in ("check", "scan") and rest:
        missing = [p for p in rest if not os.path.exists(p)]
        if missing:
            print(tx("e_gone"), clean(missing[0]))
            return 1
        return manual_scan(False, roots=rest, gui=gui)

    # ── фоновая защита и окна ──
    if cmd == "daemon":
        if os.getuid() == 0:
            print("daemon: не запускайте от root")
            return 1
        return Daemon().run()
    if cmd == "__alert" and rest:
        f = json.loads(rest[0])
        return show_alert(f, f.pop("index", 1), f.pop("total", 1))
    if cmd == "demo":
        level = int(rest[0]) if rest and rest[0] in "1234" and rest[0] else 4
        key = {4: "eicar", 3: "stealer", 2: "pipe_sh", 1: "hide"}[level]
        # несуществующий путь: кнопки демо-окна ничего не могут изменить
        f = dict(kind="file", path="/nonexistent/demo-file.sh", level=level, reasons=[(key, "")], sha="demo-%d" % level)
        rc = show_alert(f)
        if rc == 3:
            print(L("Нет графического сеанса.", "Немає графічного сеансу.", "No graphical session."))
        return rc
    if cmd == "session":
        subprocess.run(["systemctl", "--user", "import-environment", "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY"],
                       stderr=subprocess.DEVNULL)
        return subprocess.run(["systemctl", "--user", "start", "pixium-defender.service"]).returncode

    # ── установка и управление службой ──
    if cmd == "install":
        return install()
    if cmd == "uninstall":
        return uninstall()
    if cmd in ("start", "stop"):
        ok = user_systemctl(USER, cmd, "pixium-defender.service")
        print("✓" if ok else "✗ systemctl --user %s pixium-defender" % cmd)
        return 0 if ok else 1
    if cmd == "status":
        # служба держит эксклюзивную блокировку daemon.lock
        on = False
        try:
            with open(os.path.join(STATE_DIR, "daemon.lock"), "a") as lk:
                try:
                    fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    on = True
        except OSError:
            pass
        print(L("● Защита работает", "● Захист працює", "● Protection is running") if on else
              L("○ Защита НЕ работает  (pixium-defender start)", "○ Захист НЕ працює  (pixium-defender start)",
                "○ Protection is NOT running  (pixium-defender start)"))
        print(L("Ожидают решения: ", "Очікують рішення: ", "Waiting for decision: ") + str(len(load_json(PENDING, []))))
        return 0 if on else 1
    if cmd == "log":
        try:
            with open(LOG, encoding="utf-8", errors="replace") as f:
                print("".join(f.readlines()[-40:]), end="")
        except OSError:
            print("—")
        return 0

    # ── служебные команды ──
    if cmd == "test":
        dirs = user_dirs()
        d = dirs[0] if dirs else HOME
        p = os.path.join(d, "virus_test.com")
        try:
            with open(p, "xb") as f:
                f.write(EICAR + b"\n")
        except FileExistsError:
            print(L("Файл уже есть: ", "Файл уже є: ", "File already exists: ") + p)
            return 1
        print(L("Создан тестовый файл: ", "Створено тестовий файл: ", "Test file created: ") + p)
        print(L("Через пару секунд должно появиться окно.", "За кілька секунд має з’явитися вікно.",
                "A window should appear in a few seconds."))
        return 0
    if cmd == "quarantine":
        return quarantine(rest)
    if argv == ["allow", "reset"]:
        save_json(ALLOW, {})
        print("✓")
        return 0
    if cmd == "lang" and rest and rest[0] in LANG_INDEX:
        set_lang(rest[0])
        save_lang(rest[0])
        print("✓ " + LANG_INDEX[rest[0]][1])
        return 0
    print(HELP)
    return 0 if cmd in ("help", "-h", "--help") else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
