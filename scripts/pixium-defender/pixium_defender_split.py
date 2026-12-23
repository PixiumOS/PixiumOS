#!/usr/bin/env python3
"""Разрезает pixium-defender.sh на части, не меняя ни байта кода.

Запуск:  python3 pixium_defender_split.py pixium-defender.sh [папка]
Добавляются только строки-комментарии "#~", сборщик их удаляет.
"""
import os
import subprocess
import sys

# (файл, начало первой строки части, описание); порядок = порядок в оригинале
PARTS = [
    ("launcher.sh", "#!", "bash-запускатель: находит python3 и выполняет код после маркера"),
    ("config.py", "import base64", "импорты, константы, пути"),
    ("i18n.py", "# ───", "список языков, настройки JSON, выбор языка"),
    ("texts.py", "TEXT = {", "переводы интерфейса"),
    ("utils.py", "def tx(", "перевод по ключу, очистка строк, лог"),
    ("rules.py", "# ══════════════════════════ ДВИЖОК", "сигнатуры и лимиты проверки"),
    ("analyzer.py", "def match_script(", "анализ содержимого файла"),
    ("archives.py", "def scan_archive(", "проверка внутри архивов"),
    ("scanner.py", "def sha256_file(", "хеши, белый список, проверка одного файла"),
    ("processes.py", "def check_processes(", "проверка процессов и ld.so.preload"),
    ("actions.py", "# ══════════════════════════ ДЕЙСТВИЯ", "удаление, карантин, остановка процесса"),
    ("graphics.py", "# ══════════════════════════ ОКНА", "пиксельный шрифт, значки, полосы"),
    ("styles.py", 'CSS = """', "CSS окна"),
    ("gtk.py", "class Gtk:", "обёртка над GTK3 через ctypes"),
    ("alert_window.py", "def show_alert(", "окно предупреждения"),
    ("notify.py", "def gui_env(", "графическое окружение и уведомления"),
    ("daemon.py", "# ══════════════════════════ ФОНОВАЯ", "фоновая защита на inotify"),
    ("manual_scan.py", "# ══════════════════════════ РУЧНОЕ", "быстрое и полное сканирование"),
    ("install.py", "# ══════════════════════════ УСТАНОВКА", "systemd, установка, удаление"),
    ("quarantine_cli.py", "def quarantine(", "команды карантина"),
    ("main.py", 'HELP = """', "справка, разбор команд, точка входа"),
]

# комментарии над важными функциями и классами
NOTES = {
    "def analyze(": "Ядро проверки: (баллы, причина, имя в архиве). Ничего не запускает.",
    "def scan_archive(": "Обходит zip/tar/ar с лимитами против архивных бомб.",
    "def scan_file(": "None: чисто, dict: находка, False: не прочитан.",
    "def check_processes(": "Ищет подозрительные процессы в /proc.",
    "def act(": "Выполняет действие, выбранное пользователем.",
    "class Gtk:": "Минимальная привязка к системному GTK3.",
    "def show_alert(": "Показывает окно об одной находке.",
    "class Daemon:": "Следит за папками и очередью предупреждений.",
    "def collect(": "Составляет список файлов для ручной проверки.",
    "def manual_scan(": "Сканирование из терминала с прогрессом.",
    "def install(": "Копирует собранный файл в /usr/share и включает автозапуск.",
    "def main(": "Разбирает команду и запускает нужный режим.",
}

BUILD = """#!/usr/bin/env bash
# Собирает монолит из частей (порядок важен) и убирает комментарии "#~".
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
parts=(
%s
)
sed '/^#~/d' "${parts[@]}" > pixium_defender_monolith.sh
chmod +x pixium_defender_monolith.sh
echo "Готово: pixium_defender_monolith.sh"
"""


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "pixium_defender_parts"
    with open(src, "rb") as f:
        original = f.read()
    lines = original.splitlines(keepends=True)
    if any(l.startswith(b"#~") for l in lines):
        sys.exit('В файле уже есть строки "#~", разрезать нельзя.')

    starts, pos = [], 0
    for name, anchor, _ in PARTS:
        key = anchor.encode()
        while pos < len(lines) and not lines[pos].startswith(key):
            pos += 1
        if pos == len(lines):
            sys.exit("Не найдено начало части %s: %s" % (name, anchor))
        starts.append(pos)
        pos += 1
    starts.append(len(lines))

    os.makedirs(out, exist_ok=True)
    names = []
    for i, (suffix, _, about) in enumerate(PARTS):
        name = "pixium_defender_" + suffix
        names.append(name)
        chunk = lines[starts[i]:starts[i + 1]]
        body = []
        for line in chunk:
            for prefix, note in NOTES.items():
                if line.startswith(prefix.encode()):
                    body.append(("#~ %s\n" % note).encode())
            body.append(line)
        head = ("#~ %s: %s\n" % (name, about)).encode()
        body.insert(1 if i == 0 else 0, head)  # shebang остаётся первой строкой
        with open(os.path.join(out, name), "wb") as f:
            f.write(b"".join(body))

    build = os.path.join(out, "pixium_defender_build.sh")
    with open(build, "w", encoding="utf-8", newline="\n") as f:
        f.write(BUILD % "\n".join("    " + n for n in names))
    subprocess.run(["bash", build], check=True)
    with open(os.path.join(out, "pixium_defender_monolith.sh"), "rb") as f:
        if f.read() != original:
            sys.exit("ОШИБКА: сборка не совпала с оригиналом!")
    print("Проверено: монолит совпадает с оригиналом байт в байт. Частей: %d, папка: %s" % (len(names), out))


if __name__ == "__main__":
    main()
