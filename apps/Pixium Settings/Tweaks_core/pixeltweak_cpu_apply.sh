#!/bin/sh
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
