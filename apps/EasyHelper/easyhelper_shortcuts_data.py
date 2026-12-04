"""Данные для анализа горячих клавиш: схемы GNOME, названия действий, имена клавиш и модификаторов,
универсальные сочетания терминала и приложений, домены gettext."""

# ── Какие схемы gsettings анализируем: (схема, название раздела, разрешённые ключи или None)
DOCK_KEYS = {"shortcut", "app-hotkey-1"}
SCHEMAS = [
    ("org.gnome.desktop.wm.keybindings", "🪟 Окна и рабочие столы", None),
    ("org.gnome.shell.keybindings", "🐚 GNOME Shell", None),
    ("org.gnome.mutter.keybindings", "🧱 Mutter: мозаика и мониторы", None),
    ("org.gnome.mutter.wayland.keybindings", "🌊 Wayland", None),
    ("org.gnome.settings-daemon.plugins.media-keys", "🎛 Система и мультимедиа", None),
    ("org.gnome.shell.extensions.dash-to-dock", "⚓ Док", DOCK_KEYS),
]
CUSTOM_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"

# ── Системные переводы (gettext): названия клавиш на выбранном языке
GCC_DOMAINS = ("gnome-control-center-2.0", "gnome-control-center", "gnome-settings-daemon", "mutter", "gnome-shell")
LOCALE_DIRS = ("/usr/share/locale-langpack", "/usr/share/locale")

# ── Русские названия действий по ключам gsettings
KEY_RU = {
    # окна
    "close": "Закрыть окно", "minimize": "Свернуть окно", "maximize": "Развернуть окно",
    "unmaximize": "Восстановить размер окна", "toggle-maximized": "Развернуть / восстановить окно",
    "toggle-fullscreen": "Полноэкранный режим", "show-desktop": "Показать рабочий стол",
    "switch-windows": "Переключение между окнами", "switch-windows-backward": "Переключение между окнами (назад)",
    "switch-applications": "Переключение между приложениями",
    "switch-applications-backward": "Переключение между приложениями (назад)",
    "switch-group": "Переключение между окнами одного приложения",
    "switch-group-backward": "Окна одного приложения (назад)",
    "cycle-windows": "Циклический перебор окон", "cycle-windows-backward": "Перебор окон (назад)",
    "cycle-group": "Перебор окон группы", "cycle-group-backward": "Перебор окон группы (назад)",
    "switch-to-workspace-left": "Рабочий стол слева", "switch-to-workspace-right": "Рабочий стол справа",
    "switch-to-workspace-up": "Рабочий стол выше", "switch-to-workspace-down": "Рабочий стол ниже",
    "switch-to-workspace-last": "Последний рабочий стол",
    "move-to-workspace-left": "Переместить окно на рабочий стол слева",
    "move-to-workspace-right": "Переместить окно на рабочий стол справа",
    "move-to-workspace-up": "Переместить окно на рабочий стол выше",
    "move-to-workspace-down": "Переместить окно на рабочий стол ниже",
    "move-to-workspace-last": "Переместить окно на последний рабочий стол",
    "move-to-monitor-left": "Окно на монитор слева", "move-to-monitor-right": "Окно на монитор справа",
    "move-to-monitor-up": "Окно на монитор выше", "move-to-monitor-down": "Окно на монитор ниже",
    "toggle-on-all-workspaces": "Окно на всех рабочих столах",
    "activate-window-menu": "Меню окна", "begin-move": "Переместить окно с клавиатуры",
    "begin-resize": "Изменить размер окна с клавиатуры", "lower": "Опустить окно под остальные",
    "raise": "Поднять окно над остальными", "raise-or-lower": "Поднять / опустить окно",
    "panel-run-dialog": "Окно «Выполнить команду»", "panel-main-menu": "Главное меню",
    "switch-input-source": "Следующая раскладка клавиатуры",
    "switch-input-source-backward": "Предыдущая раскладка клавиатуры",
    # shell
    "toggle-overview": "Обзор окон (Activities)", "toggle-application-view": "Все приложения",
    "toggle-message-tray": "Календарь и уведомления", "focus-active-notification": "Фокус на уведомлении",
    "screenshot": "Снимок всего экрана", "screenshot-window": "Снимок окна",
    "show-screenshot-ui": "Скриншот / запись экрана (интерфейс)",
    "show-screen-recording-ui": "Запись экрана", "toggle-quick-settings": "Быстрые настройки",
    "open-application-menu": "Меню приложения", "shift-overview-up": "Обзор: сдвиг вверх",
    "shift-overview-down": "Обзор: сдвиг вниз", "toggle-tiled-left": "Прижать окно к левой половине",
    "toggle-tiled-right": "Прижать окно к правой половине", "switch-monitor": "Режим мониторов (дублировать/расширить)",
    "rotate-monitor": "Повернуть экран", "cancel-input-capture": "Отменить захват ввода",
    # media-keys
    "terminal": "Открыть терминал", "home": "Домашняя папка", "www": "Открыть браузер",
    "email": "Почта", "calculator": "Калькулятор", "search": "Поиск", "help": "Справка",
    "screensaver": "Заблокировать экран", "logout": "Меню выключения / выхода",
    "volume-up": "Громкость +", "volume-down": "Громкость −", "volume-mute": "Выключить звук",
    "mic-mute": "Выключить микрофон", "play": "Воспроизведение", "pause": "Пауза",
    "stop": "Стоп", "next": "Следующий трек", "previous": "Предыдущий трек", "eject": "Извлечь диск",
    "screenreader": "Экранный диктор", "magnifier": "Лупа (экранная)",
    "magnifier-zoom-in": "Лупа: приблизить", "magnifier-zoom-out": "Лупа: отдалить",
    "on-screen-keyboard": "Экранная клавиатура", "increase-text-size": "Увеличить текст",
    "decrease-text-size": "Уменьшить текст", "toggle-contrast": "Высокий контраст",
    "control-center": "Параметры системы", "touchpad-toggle": "Вкл/выкл тачпад",
    "touchpad-on": "Включить тачпад", "touchpad-off": "Выключить тачпад",
    "screen-brightness-up": "Яркость экрана +", "screen-brightness-down": "Яркость экрана −",
    "keyboard-brightness-up": "Подсветка клавиатуры +", "keyboard-brightness-down": "Подсветка клавиатуры −",
    "keyboard-brightness-toggle": "Подсветка клавиатуры вкл/выкл", "power": "Кнопка питания",
    "suspend": "Ждущий режим", "hibernate": "Гибернация", "rfkill": "Режим «в самолёте»",
    "rotate-video-lock": "Блокировка поворота экрана", "playback-rewind": "Перемотка назад",
    "playback-forward": "Перемотка вперёд", "playback-repeat": "Повтор", "playback-random": "Случайный порядок",
    "media": "Медиаплеер", "battery": "Показать заряд батареи", "shortcut": "Показать док (фокус на док)",
    "app-hotkey-1": "Запустить приложение из дока по номеру (Super+1 … Super+9)",
}
# Шаблоны для нумерованных ключей (рабочие столы, приложения дока)
KEY_PATTERNS = [
    (r"switch-to-workspace-(\d+)", "Перейти на рабочий стол {}"),
    (r"move-to-workspace-(\d+)", "Переместить окно на рабочий стол {}"),
    (r"switch-to-application-(\d+)", "Открыть приложение №{} из дока"),
]

# ── Отображение модификаторов и клавиш в «кнопки»
MODS = {"Primary": "Ctrl", "Control": "Ctrl", "Ctrl": "Ctrl", "Shift": "Shift", "Alt": "Alt",
        "Mod1": "Alt", "Super": "Super", "Mod4": "Super", "Meta": "Meta", "Hyper": "Hyper",
        "Release": "(отпустить)"}
KEYS = {"Return": "Enter", "Page_Up": "PgUp", "Page_Down": "PgDn", "Prior": "PgUp", "Next": "PgDn",
        "Print": "PrtSc", "Escape": "Esc", "space": "Space", "minus": "−", "plus": "+",
        "Above_Tab": "` (над Tab)", "grave": "`", "Left": "←", "Right": "→", "Up": "↑", "Down": "↓",
        "BackSpace": "⌫", "Delete": "Del", "comma": ",", "period": ".", "slash": "/",
        "bracketleft": "[", "bracketright": "]", "Super_L": "Super", "Super_R": "Super",
        "XF86AudioRaiseVolume": "Vol+", "XF86AudioLowerVolume": "Vol−", "XF86AudioMute": "Mute",
        "XF86AudioPlay": "Play", "XF86AudioPause": "Pause", "XF86AudioStop": "Stop",
        "XF86AudioNext": "Next", "XF86AudioPrev": "Prev", "XF86MonBrightnessUp": "Bright+",
        "XF86MonBrightnessDown": "Bright−", "XF86AudioMicMute": "MicMute", "XF86Calculator": "Calc",
        "XF86WWW": "WWW", "XF86Mail": "Mail", "XF86HomePage": "Home", "XF86Search": "Search"}

# ── Универсальные сочетания: (описание, подпись, [сочетания])
TERMINAL_SHORTCUTS = [
    ("Скопировать в терминале", "", ["<Primary><Shift>c"]),
    ("Вставить в терминале", "", ["<Primary><Shift>v"]),
    ("Новая вкладка терминала", "", ["<Primary><Shift>t"]),
    ("Новое окно терминала", "", ["<Primary><Shift>n"]),
    ("Прервать запущенную команду", "SIGINT", ["<Primary>c"]),
    ("Конец ввода / выйти из терминала", "EOF", ["<Primary>d"]),
    ("Очистить экран", "clear", ["<Primary>l"]),
    ("Поиск по истории команд", "reverse-search", ["<Primary>r"]),
    ("В начало строки", "", ["<Primary>a"]),
    ("В конец строки", "", ["<Primary>e"]),
    ("Удалить всё слева от курсора", "", ["<Primary>u"]),
    ("Удалить всё справа от курсора", "", ["<Primary>k"]),
    ("Удалить слово слева", "", ["<Primary>w"]),
    ("Автодополнение имён и команд", "", ["Tab"]),
    ("Приостановить программу (вернуть: fg)", "SIGTSTP", ["<Primary>z"]),
    ("Последний аргумент предыдущей команды", "", ["<Alt>period"]),
]
GENERAL_SHORTCUTS = [
    ("Копировать", "", ["<Primary>c"]), ("Вставить", "", ["<Primary>v"]),
    ("Вырезать", "", ["<Primary>x"]), ("Отменить действие", "", ["<Primary>z"]),
    ("Выделить всё", "", ["<Primary>a"]), ("Поиск на странице / в файле", "", ["<Primary>f"]),
    ("Сохранить", "", ["<Primary>s"]), ("Новая вкладка в браузере", "", ["<Primary>t"]),
    ("Закрыть вкладку", "", ["<Primary>w"]),
]
