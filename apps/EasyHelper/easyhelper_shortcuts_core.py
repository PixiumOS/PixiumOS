"""Анализ реальных горячих клавиш системы через gsettings и схемы GNOME."""
import ast
import glob
import re
import subprocess
import xml.etree.ElementTree as ET

from easyhelper_gettext_utils import sys_tr
from easyhelper_i18n import L, ui_lang
from easyhelper_shortcuts_data import (
    CUSTOM_SCHEMA, DOCK_KEYS, GCC_DOMAINS, GENERAL_SHORTCUTS, KEY_PATTERNS, KEY_RU, SCHEMAS,
    TERMINAL_SHORTCUTS,
)
from easyhelper_shortcuts_utils import looks_accel, parse_accels
from easyhelper_translations import T


def tr_items(lst):
    """Переводит описания в списке универсальных сочетаний."""
    return [(T(d), s, a) for d, s, a in lst]


def terminal_sections():
    """Универсальные разделы: терминал и общие сочетания приложений."""
    return [(T("💻 Терминал и командная строка"), tr_items(TERMINAL_SHORTCUTS)),
            (T("📝 Общие для программ"), tr_items(GENERAL_SHORTCUTS))]


def describe_key(schema, key, gcc, summaries):
    """Человекочитаемое описание ключа gsettings на выбранном языке."""
    if ui_lang() == "ru":
        if key in KEY_RU:
            return KEY_RU[key]
        for pat, tpl in KEY_PATTERNS:
            m = re.fullmatch(pat, key)
            if m:
                return tpl.format(m.group(1))
        return gcc.get((schema, key)) or summaries.get((schema, key)) or key
    # другие языки: сначала системные (переведённые) описания GNOME
    if schema.endswith("dash-to-dock") and key in DOCK_KEYS:
        return T(KEY_RU[key])
    v = gcc.get((schema, key)) or summaries.get((schema, key))
    if v:
        return v
    for pat, tpl in KEY_PATTERNS:
        m = re.fullmatch(pat, key)
        if m:
            return T(tpl).format(m.group(1))
    return key


def run_out(cmd, timeout=6):
    """Запускает команду и возвращает её stdout."""
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout


def load_summaries(ids):
    """Читает краткие описания ключей из *.gschema.xml для заданных схем."""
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
    """Читает описания действий из файлов keybindings gnome-control-center."""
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
