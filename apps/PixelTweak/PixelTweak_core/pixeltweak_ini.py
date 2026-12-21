"""Чтение и точечное изменение INI-файлов (zram-generator, gamemode)."""
import configparser
import re

from pixeltweak_utils import read_file


# Терпимое чтение: битый или отсутствующий файл даёт пустой конфиг.
def read_ini(path: str, inline=None) -> configparser.ConfigParser:
    kw = {"inline_comment_prefixes": inline} if inline else {}
    cfg = configparser.ConfigParser(interpolation=None, strict=False,
                                    allow_no_value=True, **kw)
    try:
        cfg.read_string(read_file(path))
    except configparser.Error:
        pass
    return cfg
 
 
def ini_get(cfg, section: str, key: str, default: str) -> str:
    try:
        val = cfg.get(section, key, fallback=default)
    except configparser.Error:
        return default
    return val if val else default
 
 
def ini_set(text: str, section: str, values: dict) -> str:
    """Поменять только нужные ключи в секции, не трогая остальные секции/комментарии."""
    out, done = [], set()
    in_sec = found = False
 
    def flush():
        for k, v in values.items():
            if k not in done:
                out.append(f"{k} = {v}")
                done.add(k)
 
    for line in text.splitlines():
        hm = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
        if hm:
            if in_sec:
                flush()
            in_sec = hm.group(1).strip() == section
            found = found or in_sec
            out.append(line)
            continue
        if in_sec:
            km = re.match(r"^\s*([^#;=\s][^=]*?)\s*=", line)
            if km and km.group(1) in values and km.group(1) not in done:
                out.append(f"{km.group(1)} = {values[km.group(1)]}")
                done.add(km.group(1))
                continue
        out.append(line)
    if in_sec:
        flush()
    if not found:
        if out and out[-1].strip():
            out.append("")
        out.append(f"[{section}]")
        flush()
    return "\n".join(out) + "\n"
