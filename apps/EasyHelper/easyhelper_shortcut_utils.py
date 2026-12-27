import ast
import re
from easyhelper_i18n_text import T
from easyhelper_shortcut_constants import GENERAL_SHORTCUTS, KEYS, MODS, TERMINAL_SHORTCUTS


 
 
def tr_items(lst):
    return [(T(d), s, a) for d, s, a in lst]
 
 
def terminal_sections():
    return [(T("💻 Терминал и командная строка"), tr_items(TERMINAL_SHORTCUTS)),
            (T("📝 Общие для программ"), tr_items(GENERAL_SHORTCUTS))]
 
 
def looks_accel(a: str) -> bool:
    if not a or a == "disabled" or a.startswith("/"):
        return False
    if "<" in a:
        return True
    return bool(re.fullmatch(r"(XF86\w+|F\d{1,2}|Print|Pause|Home|Escape|Cancel|Super_[LR]|Num_Lock|Scroll_Lock)", a))
 
 
def parse_accels(val: str):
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
