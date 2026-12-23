#~ pixium_defender_i18n.py: список языков, настройки JSON, выбор языка
# ───────────────────────────── языки ─────────────────────────────
LANGUAGES = [
    ("ru", "Русский", "Russian", "ru"),
    ("uk", "Українська", "Ukrainian", "uk"),
    ("en", "English", "English", "en"),
    ("fr", "Français", "French", "fr"),
    ("es", "Español", "Spanish", "es"),
    ("pt", "Português", "Portuguese", "pt"),
    ("de", "Deutsch", "German", "de"),
    ("fi", "Suomi", "Finnish", "fi"),
    ("id", "Bahasa Indonesia", "Indonesian", "id"),
    ("zh_CN", "简体中文", "Chinese (Mandarin)", "zh-CN"),
    ("hi", "हिन्दी", "Hindi", "hi"),
    ("ko", "한국어", "Korean", "ko"),
    ("tr", "Türkçe", "Turkish", "tr"),
    ("ja", "日本語", "Japanese", "ja"),
]
LANG_INDEX = {l[0]: l for l in LANGUAGES}
LANGS = [(l[0], l[1]) for l in LANGUAGES]        # код -> название на своём языке
LANG_POS = {l[0]: i for i, l in enumerate(LANGUAGES)}
RTL_LANGS = set()


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, type(default)) else default
    except (OSError, ValueError):
        return default


def save_json(path, value):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(tmp, path)


def default_lang():
    code = load_json(SETTINGS, {}).get("lang")
    if code in LANG_INDEX:
        return code
    env = os.environ.get("LC_ALL") or os.environ.get("LANG") or "ru"
    return "uk" if env.startswith("uk") else "en" if env.startswith("en") else "ru"


def save_lang(code):
    """Записывает язык в общий файл настроек, не трогая остальные ключи."""
    data = load_json(SETTINGS, {})
    data["lang"] = code
    save_json(SETTINGS, data)


CUR = default_lang()

