"""Конфигурация: идентификаторы приложения, системные пути, таймауты."""
import os


APP_ID = 'io.github.PixelTweak'
APP_NAME = 'PixelTweak'

# Системные части (ставятся один раз)
HELPER_PATH = "/usr/libexec/pixeltweak-helper"
CPU_APPLY_PATH = "/usr/libexec/pixeltweak-cpu-apply"
CPU_CONF = "/etc/pixeltweak/cpu.conf"
CPU_ORIG = "/etc/pixeltweak/cpu.orig.conf"
CPU_UNIT = "/etc/systemd/system/pixeltweak-cpu.service"
CACHECLEAN_SCRIPT = "/usr/share/cacheclean/cacheclean.sh"
CACHECLEAN_DROPIN_DIR = "/etc/systemd/system/cacheclean.timer.d"
CACHECLEAN_DROPIN_PT = CACHECLEAN_DROPIN_DIR + "/99-pixeltweak.conf"
POLICY_PATH = "/usr/share/polkit-1/actions/io.github.pixeltweak.policy"

# Настраиваемые файлы
ZRAM_CONF = "/etc/systemd/zram-generator.conf"
SYSCTL_CONF = "/etc/sysctl.d/99-pixeltweak.conf"
EARLYOOM_CONF = "/etc/default/earlyoom"
GAMEMODE_CONF = "/etc/gamemode.ini"
CACHECLEAN_SVC   = "/etc/systemd/system/cacheclean.service"
CACHECLEAN_TIMER = "/etc/systemd/system/cacheclean.timer"

PPD_UNIT = "power-profiles-daemon.service"

# Сколько ждать установку помощника (с запасом на ввод пароля), с
JOB_TIMEOUT = 180

# Журнал приложения
LOG_PATH = os.path.join(
    os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"),
    "pixeltweak.log",
)
