"""EasyHelper: чтение и разбор реальных сочетаний клавиш системы."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import ast
import glob
import re
import subprocess
import xml.etree.ElementTree as ET
from pixium_eh_i18n import GCC_DOMAINS, L, T, describe_key, sys_tr
from pixium_eh_data import CUSTOM_SCHEMA, GENERAL_SHORTCUTS, KEYS, MODS, SCHEMAS, TERMINAL_SHORTCUTS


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


# Преобразует «<Super>a» в читаемый список клавиш.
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


def run_out(cmd, timeout=6):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout


def load_summaries(ids):
    res = {}
    for p in glob.glob("/usr/share/glib-2.0/schemas/*.gschema.xml"):
        try:
            txt = open(p, encoding="utf-8").read()
            if not any(f'"{i}"' in txt for i in ids):
                continue
            root = ET.fromstring(txt)
        except Exception:
            continue
        for sc in root.iter("schema"):
            sid = sc.get("id")
            if sid not in ids:
                continue
            dom = sc.get("gettext-domain") or root.get("gettext-domain")
            for k in sc.findall("key"):
                s = k.find("summary")
                if s is not None and s.text:
                    text = s.text.strip()
                    res[(sid, k.get("name"))] = sys_tr((dom,) + GCC_DOMAINS, text, s.get("context"))
    return res


def load_gcc_descriptions():
    res = {}
    for p in glob.glob("/usr/share/gnome-control-center/keybindings/*.xml"):
        try:
            root = ET.parse(p).getroot()
        except Exception:
            continue
        for ents in root.iter("KeyListEntries"):
            schema = ents.get("schema")
            domains = (ents.get("package"),) + GCC_DOMAINS
            for e in ents.findall("KeyListEntry"):
                if schema and e.get("name") and e.get("description"):
                    res[(schema, e.get("name"))] = sys_tr(domains, e.get("description"))
    return res


def analyze_shortcuts():
    """Читает реальные комбинации системы. Возвращает (секции, статистика)."""
    stats = {"schemas": 0, "count": 0, "gsettings": True}
    sections = []
    try:
        have = set(run_out(["gsettings", "list-schemas"]).split())
    except Exception:
        have = set()
        stats["gsettings"] = False
    summaries = load_summaries({s[0] for s in SCHEMAS})
    gcc = load_gcc_descriptions()
 
    for schema, title, allow in SCHEMAS:
        if schema not in have:
            continue
        try:
            out = run_out(["gsettings", "list-recursively", schema])
        except Exception:
            continue
        items = []
        for line in out.splitlines():
            parts = line.split(" ", 2)
            if len(parts) < 3:
                continue
            _, key, val = parts
            if allow and key not in allow:
                continue
            accels = parse_accels(val)
            if accels:
                items.append((describe_key(schema, key, gcc, summaries), schema.split(".")[-1] + " · " + key, accels))
        if items:
            items.sort(key=lambda i: i[0].lower())
            sections.append((T(title), items))
            stats["schemas"] += 1
            stats["count"] += len(items)
 
    # пользовательские
    try:
        raw = run_out(["gsettings", "get", CUSTOM_SCHEMA, "custom-keybindings"]).strip()
        if raw.startswith("@as"):
            raw = raw[3:].strip()
        paths = ast.literal_eval(raw) if raw else []
        items = []
        for path in paths:
            sch = f"{CUSTOM_SCHEMA}.custom-keybinding:{path}"
            g = lambda k: ast.literal_eval(run_out(["gsettings", "get", sch, k]).strip() or "''")
            name, cmd, bind = g("name"), g("command"), g("binding")
            if looks_accel(bind):
                items.append((name or T("Без названия"),
                              L("команда: {cmd}", "command: {cmd}", "命令：{cmd}").format(cmd=cmd), [bind]))
        if items:
            sections.append((T("⭐ Ваши собственные сочетания"), items))
            stats["count"] += len(items)
    except Exception:
        pass
 
    sections.extend(terminal_sections())
    return sections, stats
