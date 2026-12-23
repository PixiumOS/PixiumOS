#~ pixium_defender_analyzer.py: анализ содержимого файла
def match_script(data):
    hits = []
    # строки-комментарии не считаются кодом
    body = re.sub(rb"(?m)^[ \t]*#(?!!).*$", b"", data)
    for key, score, pats in SCRIPT_RULES:
        if any(p.search(body) for p in pats):
            hits.append((score, key))
    if SECRETS.search(body) and SENDS.search(body):
        hits.append((85, "stealer"))
    if ENCRYPTS.search(body) and MASSLOOP.search(body) and REMOVES.search(body):
        hits.append((80, "ransom"))
    if KEYGRAB.search(body) and (SENDS.search(body) or b"smtplib" in body):
        hits.append((70, "keylog"))
    if b"socket" in body and re.search(rb"\.connect\s*\(", body) and re.search(rb"dup2\s*\(", body) \
            and re.search(rb"(/bin/(ba)?sh|pty\.spawn)", body):
        hits.append((95, "revshell"))
    return hits


class Budget:
    def __init__(self, cfg):
        self.entries = cfg["entries"]
        self.total = cfg["total"]


#~ Ядро проверки: (баллы, причина, имя в архиве). Ничего не запускает.
def analyze(data, name, cfg, path="", mode=0, depth=0, budget=None, fobj=None, size=None):
    """Возвращает список (баллы, ключ_причины, имя_внутри_архива). Ничего не запускает и не пишет."""
    out = []
    size = len(data) if size is None else size
    base = os.path.basename(name)
    low = base.lower()
    ext = os.path.splitext(low)[1]

    def add(score, key):
        out.append((score, key, ""))

    at = data.find(EICAR)
    if at == 0 and size <= 128 and not data[len(EICAR):].strip():
        add(100, "eicar")
        return out
    if at >= 0:
        add(30, "eicar_in")

    if DOUBLE_EXT.search(low):
        add(72, "double_ext")
    if "‮" in base:
        add(75, "rtlo")

    head = data[:8]
    is_elf = head.startswith(b"\x7fELF")
    is_pe = head.startswith(b"MZ") and len(data) > 0x40 and \
        data[struct.unpack_from("<I", data, 0x3c)[0]:][:4] == b"PE\0\0"

    if ext in MEDIA_EXT and (is_elf or is_pe):
        add(80, "fake_type")
    elif ext in MEDIA_EXT - {".txt"} and head.startswith(b"#!"):
        add(55, "fake_type")

    if is_elf:
        if b"UPX!" in data[:4096] or b"$Info: This file is packed with the UPX" in data:
            add(45, "packed")
        if re.search(rb"stratum\d?\+(tcp|ssl|tls)://[\w.-]{4,}:\d", data) or (b"donate-level" in data and b"randomx" in data.lower()):
            add(75, "miner")
        if re.search(rb"/bin/busybox (MIRAI|ECCHI|GAFGYT|SATORI)", data):
            add(95, "botnet")
        if path.startswith(TEMP_DIRS) and not path.startswith("/tmp/.mount_"):
            add(35, "tmp_elf")
        elif depth == 0 and base.startswith(".") and path.startswith(HOME + "/") and mode & 0o111:
            add(45, "hidden_elf")
    elif is_pe:
        apis = sum(a in data for a in (b"CreateRemoteThread", b"WriteProcessMemory", b"VirtualAllocEx",
                                       b"NtUnmapViewOfSection", b"SetWindowsHookEx", b"GetAsyncKeyState"))
        if apis >= 3:
            add(60, "inject")
        if b"UPX0" in data[:4096] and apis >= 1:
            add(40, "packed")
        if re.search(rb"vssadmin(\.exe)?\s+delete\s+shadows", data, re.I):
            add(90, "ransom")
    elif head.startswith(b"%PDF"):
        if re.search(rb"/Launch\b", data):
            add(60, "pdf_launch")
        if re.search(rb"/(JavaScript|JS)\b", data) and re.search(rb"/(OpenAction|AA)\b", data):
            add(45, "pdf_js")

    # ── архивы ──
    kind = None
    if head.startswith(b"PK\x03\x04"):
        kind = "zip"
    elif head.startswith((b"\x1f\x8b", b"BZh", b"\xfd7zXZ\0")) or data[257:262] == b"ustar":
        kind = "tar"
    elif head.startswith(b"!<arch>\n"):
        kind = "ar"
    if kind and depth < cfg["depth"]:
        budget = budget or Budget(cfg)
        stream = fobj if fobj is not None else io.BytesIO(data)
        try:
            stream.seek(0)
            out.extend(scan_archive(kind, stream, data, base, cfg, depth, budget))
        except (OSError, ValueError, EOFError, RuntimeError, KeyError, NotImplementedError, struct.error,
                zipfile.BadZipFile, tarfile.TarError, lzma.LZMAError, zlib.error):
            pass
        return out

    # ── скрипты и тексты ──
    textish = not (is_elf or is_pe) and b"\0" not in data[:4096]
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        data = data.decode("utf-16", "ignore").encode()
        textish = True
    scripty = textish and (head.startswith(b"#!") or ext in SCRIPT_EXT or low in RC_NAMES or bool(mode & 0o111)
                           or "/autostart/" in path or "/cron" in path or "/systemd/user/" in path)
    if textish:
        if scripty:
            hits = match_script(data)
            for m in list(B64.finditer(data))[:40]:
                blob = m.group()[:200000]
                try:
                    dec = base64.b64decode(blob + b"=" * (-len(blob) % 4))
                except (binascii.Error, ValueError):
                    continue
                if EICAR in dec:
                    hits.append((80, "b64_hidden"))
                elif b"\0" not in dec[:200] and any(s >= 50 for s, _ in match_script(dec)):
                    hits.append((85, "b64_hidden"))
                    break
            if ext == ".desktop" and hits:
                hits.append((80, "launcher"))
            out.extend((s, k, "") for s, k in hits)
        else:
            for key, score, pats in SCRIPT_RULES:
                if key == "note" and any(p.search(data) for p in pats):
                    add(score, key)
        if head.startswith(b"{\\rtf") and b"\\objdata" in data:
            add(40, "macro")
    return out


