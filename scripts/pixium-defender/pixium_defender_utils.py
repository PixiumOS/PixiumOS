#~ pixium_defender_utils.py: перевод по ключу, очистка строк, лог
def tx(key, lang=None):
    row = TEXT.get(key)
    if not row:
        return key
    return row[LANG_POS.get(lang or CUR, 2)]


def L(ru, uk, en):
    """Сообщения терминала: ru / uk, для остальных языков — английский."""
    return (ru, uk, en)[{"ru": 0, "uk": 1}.get(CUR, 2)]


def clean(s):
    """Безопасный для показа текст: без управляющих и «переворачивающих» символов."""
    s = s.encode("utf-8", "replace").decode("utf-8")
    return re.sub("[\x00-\x1f\x7f​-‏‪-‮⁦-⁩]", "?", s)


def log(msg):
    try:
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > 1_000_000:
            os.replace(LOG, LOG + ".1")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%F %T ") + clean(msg) + "\n")
    except OSError:
        pass


