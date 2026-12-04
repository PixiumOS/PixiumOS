"""
Общие константы PixelTweak: идентификатор приложения, системные пути, путь к журналу.
Константы, относящиеся к одной вкладке (ZRAM, sysctl и т. д.), лежат в модулях этих вкладок.
"""
import os

APP_ID = 'io.github.PixelTweak'
APP_NAME = 'PixelTweak'

# ── Системные части: helper, polkit-правило, скрипты (ставятся один раз) ──
HELPER_PATH = "/usr/libexec/pixeltweak-helper"
CPU_APPLY_PATH = "/usr/libexec/pixeltweak-cpu-apply"
CPU_CONF = "/etc/pixeltweak/cpu.conf"
CPU_ORIG = "/etc/pixeltweak/cpu.orig.conf"
CPU_UNIT = "/etc/systemd/system/pixeltweak-cpu.service"
CACHECLEAN_SCRIPT = "/usr/share/cacheclean/cacheclean.sh"
CACHECLEAN_DROPIN_DIR = "/etc/systemd/system/cacheclean.timer.d"
CACHECLEAN_DROPIN_PT = CACHECLEAN_DROPIN_DIR + "/99-pixeltweak.conf"
POLICY_PATH = "/usr/share/polkit-1/actions/io.github.pixeltweak.policy"

# Таймаут установки помощника (с запасом на ввод пароля), секунды
JOB_TIMEOUT = 180

# Журнал действий пользователя
LOG_PATH = os.path.join(
    os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"),
    "pixeltweak.log",
)
