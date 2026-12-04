"""Установка и удаление: копирование в /usr/share, команда в /usr/bin, пользовательская служба systemd, автозапуск."""
import os
import pwd
import shutil
import subprocess

from pixium_defender_config import (INSTALL_DIR, INSTALLED, BIN_LINK, UNIT_FILE, AUTOSTART,
                                    LAUNCHER, APP_DIR, APP_MODULES)

UNIT = """[Unit]
Description=Pixium Defender background protection
ConditionUser=!@system
StartLimitIntervalSec=0

[Service]
ExecStart=/usr/bin/env bash %s daemon
Restart=always
RestartSec=5
Nice=10
IOSchedulingClass=idle
CPUWeight=20
MemoryHigh=250M
NoNewPrivileges=yes

[Install]
WantedBy=default.target
""" % INSTALLED

DESKTOP = """[Desktop Entry]
Type=Application
Name=Pixium Defender
Exec=/usr/bin/pixium-defender session
NoDisplay=true
Terminal=false
X-GNOME-Autostart-enabled=true
"""


def user_systemctl(user, *args):
    """systemctl --user от имени пользователя user (через runuser, если мы root)."""
    uid = pwd.getpwnam(user).pw_uid
    run = "/run/user/%d" % uid
    cmd = ["systemctl", "--user", *args]
    if os.getuid() != uid:
        cmd = ["runuser", "-u", user, "--", "env", "XDG_RUNTIME_DIR=" + run,
               "DBUS_SESSION_BUS_ADDRESS=unix:path=%s/bus" % run, *cmd]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def need_root(cmd):
    """Перезапускает себя через sudo, если нет прав root."""
    if os.geteuid() != 0:
        print("Пароль нужен только сейчас: запись в /usr/share.")
        os.execvp("sudo", ["sudo", "/usr/bin/env", "bash", LAUNCHER, cmd])


def write_file(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), mode=0o755, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, mode)


def app_files():
    """Пары (откуда, куда) для установки: сначала модули, запускающий скрипт последним."""
    pairs = [(os.path.join(APP_DIR, m), os.path.join(INSTALL_DIR, m)) for m in APP_MODULES]
    return pairs + [(LAUNCHER, INSTALLED)]


def install():
    need_root("install")
    os.umask(0o022)
    os.makedirs(INSTALL_DIR, mode=0o755, exist_ok=True)
    os.chmod(INSTALL_DIR, 0o755)
    for src, dst in app_files():
        if os.path.realpath(src) != dst:
            shutil.copyfile(src, dst + ".new")
            os.chmod(dst + ".new", 0o755 if dst == INSTALLED else 0o644)
            os.replace(dst + ".new", dst)
    if os.path.lexists(BIN_LINK):
        os.unlink(BIN_LINK)
    os.symlink(INSTALLED, BIN_LINK)
    write_file(UNIT_FILE, UNIT)
    write_file(AUTOSTART, DESKTOP)
    ok = subprocess.run(["systemctl", "--global", "enable", "pixium-defender.service"]).returncode == 0
    print("✓ Файл: " + INSTALLED)
    print("✓ Команда: pixium-defender")
    print(("✓ Автозапуск для всех пользователей включён" if ok else "✗ Не удалось включить автозапуск (systemd)"))
    # запускаем защиту сразу для пользователя, вызвавшего sudo
    user = os.environ.get("SUDO_USER")
    if user and user != "root":
        user_systemctl(user, "daemon-reload")
        if user_systemctl(user, "restart", "pixium-defender.service"):
            print("✓ Защита уже работает в фоне")
        else:
            print("! Защита запустится после следующего входа в систему")
    print("\nПроверка:  pixium-defender test")
    return 0 if ok else 1


def uninstall():
    need_root("uninstall")
    user = os.environ.get("SUDO_USER")
    if user and user != "root":
        user_systemctl(user, "stop", "pixium-defender.service")
    subprocess.run(["systemctl", "--global", "disable", "pixium-defender.service"])
    for p in (UNIT_FILE, AUTOSTART, BIN_LINK) + tuple(dst for _src, dst in app_files()):
        if os.path.lexists(p):
            os.unlink(p)
    try:
        os.rmdir(INSTALL_DIR)
    except OSError:
        pass
    if user and user != "root":
        user_systemctl(user, "daemon-reload")
    print("Pixium Defender удалён. Карантин и настройки в домашней папке сохранены.")
    return 0
