import re
from easyhelper_i18n import CUR, UI_LANG, mt
from easyhelper_i18n_registry import DESC_OFF
from easyhelper_tr_commands import DESC_TR
from easyhelper_tr_strings import TR


 
 
def T(s):
    """Перевод строки-ключа (русский оригинал) на выбранный язык."""
    if UI_LANG == "ru":
        return s
    e = TR.get(s)
    if not e:
        return s
    if UI_LANG == "en":
        return e[0]
    if UI_LANG == "zh":
        return e[1]
    if e[0] == s:
        return s
    return mt(e[0])
 
 
# Переводы «плейсхолдеров» в командах: <пакет> → <package> / <软件包>
PH = {
    "пакет": ("package", "软件包"), "слово": ("word", "关键词"), "файл.deb": ("file.deb", "文件.deb"),
    "имя": ("name", "名称"), "папка": ("folder", "文件夹"), "откуда": ("from", "源"),
    "куда": ("to", "目标"), "файл": ("file", "文件"), "текст": ("text", "文本"),
    "архив.tar.gz": ("archive.tar.gz", "压缩包.tar.gz"), "цель": ("target", "目标"),
    "ссылка": ("link", "链接"), "PID": ("PID", "PID"), "сервис": ("service", "服务"),
    "команда": ("command", "命令"),
}
 
 
def tr_cmd(cmd):
    if UI_LANG == "ru":
        return cmd
 
    def rep(m):
        name = m.group(1)
        v = PH.get(name)
        if not v:
            return "<" + name + ">"
        if UI_LANG == "en":
            w = v[0]
        elif UI_LANG == "zh":
            w = v[1]
        else:
            w = v[0]
            if "." not in w and w != "PID":
                w = mt(w)
            w = w.replace("<", "").replace(">", "").strip() or v[0]
        return "<" + w + ">"
 
    return re.sub(r"<([^<>]+)>", rep, cmd)


 
 
def tr_desc(cmd, desc):
    if UI_LANG == "ru":
        return desc
    e = DESC_TR.get(cmd)
    if not e:
        return desc
    if UI_LANG == "en":
        return e[0]
    if UI_LANG == "zh":
        return e[1]
    return DESC_OFF.get(cmd, {}).get(CUR) or e[0]
