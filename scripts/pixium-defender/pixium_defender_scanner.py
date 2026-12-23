#~ pixium_defender_scanner.py: хеши, белый список, проверка одного файла
def sha256_file(path):
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError("not a regular file")
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


try:
    SELF_HASH = sha256_file(os.path.realpath(SELF))
except OSError:
    SELF_HASH = ""


def path_allowed(path):
    """«Это безопасно» запоминается и по пути — но только для обычных данных (не программ и не скриптов).
    Так файл, который постоянно меняется (например, история буфера обмена), не вызывает тревогу снова."""
    if path.startswith("/etc/") or path not in set(load_json(ALLOW, {}).values()):
        return False
    low = os.path.basename(path).lower()
    if os.path.splitext(low)[1] in SCRIPT_EXT or low in RC_NAMES or EXEC_EXT.search(low) \
            or any(s in path for s in ("/autostart/", "/cron", "/systemd/user/")):
        return False
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o111:
                return False
            head = f.read(8)
    except OSError:
        return False
    return not head.startswith((b"\x7fELF", b"MZ", b"#!", b"%PDF", b"PK"))


def level_of(score):
    return 4 if score >= 90 else 3 if score >= 70 else 2 if score >= 40 else 1 if score >= 25 else 0


#~ None: чисто, dict: находка, False: не прочитан.
def scan_file(path, cfg):
    """None — чисто; dict — находка; False — файл не удалось прочитать."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return False
    try:
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode):
                return None
            data = f.read(cfg["limit"])
            if st.st_size > len(data):
                if data.startswith((b"\x7fELF", b"MZ", b"%PDF")):
                    f.seek(max(len(data), st.st_size - (1 << 20)))
                    data += f.read(1 << 20)
            hits = analyze(data, path, cfg, path, st.st_mode, fobj=f, size=st.st_size)
    except OSError:
        return False
    except Exception as e:  # повреждённый файл не должен ронять защиту
        log("scan error %s: %r" % (path, e))
        return False
    if not hits:
        return None
    hits.sort(key=lambda h: -h[0])
    keys = list(OrderedDict((h[1], h[2]) for h in reversed(hits)).items())[::-1]
    score = min(100, hits[0][0] + min(20, 8 * (len(keys) - 1)))
    # системные файлы из пакетов: сообщаем только о серьёзном
    if st.st_uid == 0 and path.startswith(("/usr/", "/bin/", "/sbin/", "/lib", "/snap/", "/boot/")) and score < 90:
        return None
    if not level_of(score):
        return None
    try:
        digest = sha256_file(path)
    except OSError:
        return False
    if digest == SELF_HASH or digest in load_json(ALLOW, {}) or path_allowed(path):
        return None
    return dict(kind="file", path=path, level=level_of(score), reasons=keys[:4], sha=digest)


