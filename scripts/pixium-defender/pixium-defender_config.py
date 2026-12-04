"""Конфигурация: версия, расположение программы, пути установки и пользовательские файлы состояния."""
import os
import pwd

VERSION = "1.0"
NAME = "pixium-defender"

# >>> layout
# Где лежит сама программа: запускающий скрипт и модули находятся в одной папке.
APP_DIR = os.path.dirname(os.path.realpath(__file__))
LAUNCHER = os.path.join(APP_DIR, "pixium-defender.sh")
APP_MODULES = (
    "pixium_defender_main.py", "pixium_defender_config.py", "pixium_defender_utils.py",
    "pixium_defender_strings.py", "pixium_defender_i18n.py", "pixium_defender_rules.py",
    "pixium_defender_engine.py", "pixium_defender_scanner.py", "pixium_defender_actions.py",
    "pixium_defender_graphics.py", "pixium_defender_gtk.py", "pixium_defender_notify.py",
    "pixium_defender_alert.py", "pixium_defender_fs.py", "pixium_defender_daemon.py",
    "pixium_defender_manual.py", "pixium_defender_install.py", "pixium_defender_quarantine.py",
)
# <<< layout

# Системные пути установки
INSTALL_DIR = "/usr/share/pixium-defender"
INSTALLED = INSTALL_DIR + "/pixium-defender.sh"
BIN_LINK = "/usr/bin/pixium-defender"
UNIT_FILE = "/etc/systemd/user/pixium-defender.service"
AUTOSTART = "/etc/xdg/autostart/pixium-defender.desktop"

HOME = os.path.expanduser("~")
USER = pwd.getpwuid(os.getuid()).pw_name


def xdg(var, default):
    """Каталог XDG из переменной окружения или значение по умолчанию внутри HOME."""
    return os.environ.get(var) or os.path.join(HOME, default)


# Пользовательские каталоги и файлы состояния
CONF_DIR = os.path.join(xdg("XDG_CONFIG_HOME", ".config"), NAME)
DATA_DIR = os.path.join(xdg("XDG_DATA_HOME", ".local/share"), NAME)
STATE_DIR = os.path.join(xdg("XDG_STATE_HOME", ".local/state"), NAME)
QUAR_DIR = os.path.join(DATA_DIR, "quarantine")
# Язык общий с EasyHelper: тот же файл ~/.local/share/easyhelper/settings.json (ключ "lang")
SETTINGS = os.path.join(xdg("XDG_DATA_HOME", ".local/share"), "easyhelper", "settings.json")
ALLOW = os.path.join(CONF_DIR, "allow.json")
PENDING = os.path.join(STATE_DIR, "pending.json")
HEARTBEAT = os.path.join(STATE_DIR, "heartbeat")
LOG = os.path.join(STATE_DIR, "defender.log")
