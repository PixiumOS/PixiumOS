#!/usr/bin/env bash
# Собирает монолит из частей (порядок важен) и убирает комментарии "#~".
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
parts=(
    pixium_defender_launcher.sh
    pixium_defender_config.py
    pixium_defender_i18n.py
    pixium_defender_texts.py
    pixium_defender_utils.py
    pixium_defender_rules.py
    pixium_defender_analyzer.py
    pixium_defender_archives.py
    pixium_defender_scanner.py
    pixium_defender_processes.py
    pixium_defender_actions.py
    pixium_defender_graphics.py
    pixium_defender_styles.py
    pixium_defender_gtk.py
    pixium_defender_alert_window.py
    pixium_defender_notify.py
    pixium_defender_daemon.py
    pixium_defender_manual_scan.py
    pixium_defender_install.py
    pixium_defender_quarantine_cli.py
    pixium_defender_main.py
)
sed '/^#~/d' "${parts[@]}" > pixium_defender_monolith.sh
chmod +x pixium_defender_monolith.sh
echo "Готово: pixium_defender_monolith.sh"
