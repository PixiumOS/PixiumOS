"""
Файлы, которые PixelTweak один раз ставит в систему: помощник, скрипт применения CPU,
шаблон cacheclean.sh, polkit-правило, а также код одноразовой установки (bootstrap).
"""
from pixeltweak_constants import (
    CACHECLEAN_SCRIPT,
    CPU_APPLY_PATH,
    HELPER_PATH,
    POLICY_PATH,
)
from pixeltweak_helper_src import HELPER_SRC

# Применяет настройки CPU напрямую через sysfs (без cpupower!). Порядок min/max
# и границы учитываются для каждого ядра отдельно — корректно для P/E-ядер.
CPU_APPLY_SRC = r'''#!/bin/sh
# PixelTweak: применить политику CPU через sysfs. Аргумент: файл настроек или --reset.
if [ "${1:-}" = "--reset" ]; then
    rc=0
    for d in /sys/devices/system/cpu/cpu[0-9]*/cpufreq; do
        [ -d "$d" ] || continue
        avail=$(cat "$d/scaling_available_governors" 2>/dev/null || echo "")
        for g in schedutil powersave ondemand performance; do
            case " $avail " in
                *" $g "*) echo "$g" > "$d/scaling_governor" 2>/dev/null || rc=1; break ;;
            esac
        done
        hw_min=$(cat "$d/cpuinfo_min_freq" 2>/dev/null || echo 0)
        hw_max=$(cat "$d/cpuinfo_max_freq" 2>/dev/null || echo 0)
        cur_max=$(cat "$d/scaling_max_freq" 2>/dev/null || echo 0)
        if [ "$hw_min" -gt 0 ] && [ "$hw_max" -gt 0 ]; then
            if [ "$hw_min" -gt "$cur_max" ]; then
                echo "$hw_max" > "$d/scaling_max_freq" || rc=1
                echo "$hw_min" > "$d/scaling_min_freq" || rc=1
            else
                echo "$hw_min" > "$d/scaling_min_freq" || rc=1
                echo "$hw_max" > "$d/scaling_max_freq" || rc=1
            fi
        fi
    done
    exit $rc
fi

CONF="${1:-/etc/pixeltweak/cpu.conf}"
if [ ! -r "$CONF" ]; then
    echo "Файл настроек не найден: $CONF" >&2
    exit 1
fi
GOVERNOR=""; MIN_KHZ=""; MAX_KHZ=""
. "$CONF"
rc=0
for d in /sys/devices/system/cpu/cpu[0-9]*/cpufreq; do
    [ -d "$d" ] || continue
    if [ -n "$GOVERNOR" ] && [ -w "$d/scaling_governor" ]; then
        echo "$GOVERNOR" > "$d/scaling_governor" || rc=1
    fi
    if [ -n "$MIN_KHZ" ] && [ -n "$MAX_KHZ" ]; then
        hw_min=$(cat "$d/cpuinfo_min_freq" 2>/dev/null || echo 0)
        hw_max=$(cat "$d/cpuinfo_max_freq" 2>/dev/null || echo 0)
        cur_max=$(cat "$d/scaling_max_freq" 2>/dev/null || echo 0)
        lo=$MIN_KHZ; hi=$MAX_KHZ
        [ "$hw_min" -gt 0 ] && [ "$lo" -lt "$hw_min" ] && lo=$hw_min
        [ "$hw_max" -gt 0 ] && [ "$hi" -gt "$hw_max" ] && hi=$hw_max
        [ "$lo" -gt "$hi" ] && lo=$hi
        if [ "$lo" -gt "$cur_max" ]; then
            echo "$hi" > "$d/scaling_max_freq" || rc=1
            echo "$lo" > "$d/scaling_min_freq" || rc=1
        else
            echo "$lo" > "$d/scaling_min_freq" || rc=1
            echo "$hi" > "$d/scaling_max_freq" || rc=1
        fi
    fi
done
exit $rc
'''

# Минимальный шаблон cacheclean.sh. Используется ТОЛЬКО если файла нет вовсе —
# существующий (кастомный) скрипт никогда не перезаписывается.
CACHE_SCRIPT_SRC = "#!/bin/sh\nsync\necho 3 > /proc/sys/vm/drop_caches\n"

POLICY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1.0/policyconfig.dtd">
<policyconfig>
  <vendor>PixelTweak</vendor>
  <action id="io.github.PixelTweak.apply">
    <description>Change system performance settings</description>
    <description xml:lang="ru">Изменить системные настройки производительности</description>
    <message>PixelTweak wants to change system performance settings (ZRAM, kernel, CPU, EarlyOOM, GameMode, cache cleaning)</message>
    <message xml:lang="ru">PixelTweak хочет изменить настройки производительности (ZRAM, ядро, CPU, EarlyOOM, GameMode, очистка кэша)</message>
    <defaults>
      <allow_any>no</allow_any>
      <allow_inactive>no</allow_inactive>
      <allow_active>auth_admin_keep</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/libexec/pixeltweak-helper</annotate>
  </action>
</policyconfig>
"""

# Что должно лежать в системе (путь, содержимое, права)
BOOTSTRAP_FILES = [
    (HELPER_PATH, HELPER_SRC, 0o755),
    (CPU_APPLY_PATH, CPU_APPLY_SRC, 0o755),
    (CACHECLEAN_SCRIPT, CACHE_SCRIPT_SRC, 0o755),
    (POLICY_PATH, POLICY_XML, 0o644),
]

# Файлы из BOOTSTRAP_FILES, которые создаются только если их ещё нет и никогда не
# перезаписываются (пользовательский cacheclean.sh с уведомлениями и т. п.)
PRESERVE_IF_EXISTS = {CACHECLEAN_SCRIPT}

# Одноразовая установка (единственный «страшный» запрос пароля — перед ним показывается объяснение)
BOOTSTRAP_CODE = r'''
import json, os, sys, tempfile
for f in json.load(sys.stdin):
    if f.get("keep_existing") and os.path.exists(f["path"]):
        continue
    d = os.path.dirname(f["path"])
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".pixeltweak-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f["content"])
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp, f["mode"])
    os.chown(tmp, 0, 0)
    os.replace(tmp, f["path"])
'''
