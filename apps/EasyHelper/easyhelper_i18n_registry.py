 
# Порядок языков в офлайн-таблицах (после английского оригинала)
LANG_ORDER = ("uk", "fr", "es", "pt", "de", "fi", "id", "hi", "ko", "tr", "ja")
OFFLINE = {c: {} for c in LANG_ORDER}     # язык -> {английский текст: перевод}
DESC_OFF = {}                             # команда -> {язык: описание}
 
 
def reg_rows(rows):
    """Строка: (english, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(LANG_ORDER):
            print("offline row skipped:", r[0])
            continue
        for code, tr in zip(LANG_ORDER, r[1:]):
            OFFLINE[code][r[0]] = tr
 
 
def reg_desc(rows):
    """Строка: (команда, uk, fr, es, pt, de, fi, id, hi, ko, tr, ja)."""
    for r in rows:
        if len(r) != 1 + len(LANG_ORDER):
            print("offline desc skipped:", r[0])
            continue
        DESC_OFF[r[0]] = dict(zip(LANG_ORDER, r[1:]))
