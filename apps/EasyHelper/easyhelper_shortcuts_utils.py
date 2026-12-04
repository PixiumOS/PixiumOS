"""Утилиты разбора горячих клавиш: проверка, парсинг значений gsettings и красивое отображение."""
import ast
import re

from easyhelper_shortcuts_data import KEYS, MODS
from easyhelper_translations import T


def looks_accel(a: str) -> bool:
    """Похоже ли значение на сочетание клавиш (а не путь, 'disabled' или мусор)."""
    if not a or a == "disabled" or a.startswith("/"):
        return False
    if "<" in a:
        return True
    return bool(re.fullmatch(r"(XF86\w+|F\d{1,2}|Print|Pause|Home|Escape|Cancel|Super_[LR]|Num_Lock|Scroll_Lock)", a))


def parse_accels(val: str):
    """Разбирает значение gsettings (строка или список) в список сочетаний."""
    v = val.strip()
    if v.startswith("@as"):
        v = v[3:].strip()
    try:
        x = ast.literal_eval(v)
    except Exception:
        return []
    if isinstance(x, str):
        x = [x]
    if not isinstance(x, (list, tuple)):
        return []
    return [a for a in x if isinstance(a, str) and looks_accel(a)]


def pretty_accel(accel: str):
    """'<Primary><Shift>c' → ['Ctrl', 'Shift', 'C'] (для отрисовки «кнопок»)."""
    mods = re.findall(r"<(\w+)>", accel)
    key = re.sub(r"<\w+>", "", accel)
    parts = [T(MODS.get(m, m)) for m in mods]
    if key:
        if key in KEYS:
            k = T(KEYS[key])
        elif key.startswith("XF86"):
            k = key[4:]
        elif len(key) == 1:
            k = key.upper()
        else:
            k = key
        parts.append(k)
    return parts
