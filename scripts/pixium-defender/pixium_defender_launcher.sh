#!/usr/bin/env bash
#~ pixium_defender_launcher.sh: bash-запускатель: находит python3 и выполняет код после маркера
# ══════════════════════════════════════════════════════════════════════════════
#  Pixium Defender — лёгкий локальный антивирус для Ubuntu / Ubuntu-based / Rhino
#  Один файл. Без ClamAV, без pip-пакетов, без сети.
#  Использует только то, что уже есть в Ubuntu Desktop: bash, python3 (стандартная
#  библиотека), системный GTK3 (окна) и systemd (фоновая работа).
#
#  Установка (пароль нужен один раз, потому что пишем в /usr/share):
#      sudo bash pixium-defender.sh install
#  Дальше из любой папки, без пароля:
#      pixium-defender quick scan
#      pixium-defender full scan
#      pixium-defender help
# ══════════════════════════════════════════════════════════════════════════════
SELF="$(readlink -f -- "${BASH_SOURCE[0]}")"
PY=/usr/bin/python3
if [ ! -x "$PY" ]; then
    echo "Pixium Defender: не найден $PY" >&2
    exit 1
fi
exec "$PY" -I -c '
import sys
path = sys.argv[1]
code = open(path, encoding="utf-8").read().split("\n#__PYTHON__\n", 1)[1]
sys.argv = [path] + sys.argv[2:]
exec(compile(code, "pixium-defender", "exec"), globals())
' "$SELF" "$@"
exit 1
#__PYTHON__
