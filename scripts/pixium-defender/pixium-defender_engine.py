"""Движок анализа содержимого: скрипты, ELF/PE/PDF, вложенные архивы. Ничего не запускает и не пишет на диск."""
import base64
import binascii
import bz2
import gzip
import io
import lzma
import os
import re
import struct
import tarfile
import zipfile
import zlib

from pixium_defender_config import HOME
from pixium_defender_rules import (EICAR, SCRIPT_RULES, SECRETS, SENDS, ENCRYPTS, MASSLOOP, REMOVES, KEYGRAB,
                                   SCRIPT_EXT, RC_NAMES, MEDIA_EXT, DOUBLE_EXT, EXEC_EXT, B64, TEMP_DIRS)


def match_script(data):
    """Проверяет текст скрипта по SCRIPT_RULES и составным признакам. Возвращает [(баллы, ключ)]."""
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
    """Общий лимит на разбор архива: сколько вложений и байт ещё можно прочитать."""

    def __init__(self, cfg):
        self.entries = cfg["entries"]
        self.total = cfg["total"]


def level_of(score):
    """Баллы → уровень угрозы 0..4."""
    return 4 if score >= 90 else 3 if score >= 70 else 2 if score >= 40 else 1 if score >= 25 else 0


def analyze(data, name, cfg, path="", mode=0, depth=0, budget=None, fobj=None, size=None):
    """Возвращает список (баллы, ключ_причины, имя_внутри_архива). Ничего не запускает и не пишет."""
    out = []
    size = len(data) if size is None else size
    base = os.path.basename(name)
    low = base.lower()
    ext = os.path.splitext(low)[1]

    def add(score, key):
        out.append((score, key, ""))

    # ── тестовый файл EICAR ──
    at = data.find(EICAR)
    if at == 0 and size <= 128 and not data[len(EICAR):].strip():
        add(100, "eicar")
        return out
    if at >= 0:
        add(30, "eicar_in")

    # ── маскировка имени ──
    if DOUBLE_EXT.search(low):
        add(72, "double_ext")
    if "\u202e" in base:
        add(75, "rtlo")

    # ── бинарные форматы ──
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
            # опасный код, спрятанный в base64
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
            # в обычных текстах ищем только записку вымогателя
            for key, score, pats in SCRIPT_RULES:
                if key == "note" and any(p.search(data) for p in pats):
                    add(score, key)
        if head.startswith(b"{\\rtf") and b"\\objdata" in data:
            add(40, "macro")
    return out


def scan_archive(kind, stream, data, base, cfg, depth, budget):
    """Разбирает zip / ar / tar (и одиночные gz/bz2/xz) и рекурсивно анализирует вложения в пределах budget."""
    found = []

    def child(member_name, blob, size, mode=0):
        for s, k, inner in analyze(blob, member_name, cfg, "", mode, depth + 1, budget, size=size):
            found.append((s, k, member_name + (" › " + inner if inner else "")))

    def take(size):
        if budget.entries <= 0 or budget.total <= 0:
            return 0
        n = min(size, cfg["limit"], budget.total)
        budget.entries -= 1
        budget.total -= n
        return n

    if kind == "zip":
        with zipfile.ZipFile(stream) as z:
            infos = z.infolist()
            usize = sum(i.file_size for i in infos)
            csize = sum(i.compress_size for i in infos) or 1
            if usize > 2 << 30 and usize / csize > 200:
                found.append((50, "bomb", ""))
            for i in infos:
                low = i.filename.lower()
                if low.endswith("vbaproject.bin"):
                    blob = z.read(i) if i.file_size < 8 << 20 and not i.flag_bits & 1 else b""
                    auto = re.search(rb"(Auto_?Open|Document_?Open|Workbook_?Open)", blob.replace(b"\0", b""), re.I)
                    found.append((60 if auto else 30, "macro_auto" if auto else "macro", ""))
                if i.is_dir():
                    continue
                if i.flag_bits & 1:
                    if EXEC_EXT.search(low):
                        found.append((45, "enc_zip", i.filename))
                    continue
                if DOUBLE_EXT.search(low):
                    found.append((72, "double_ext", i.filename))
                n = take(i.file_size)
                if budget.entries <= 0:
                    break
                if not n:
                    continue
                with z.open(i) as f:
                    child(i.filename, f.read(n), i.file_size, i.external_attr >> 16)
    elif kind == "ar":
        stream.seek(8)
        while budget.entries > 0:
            h = stream.read(60)
            if len(h) < 60:
                break
            mname = h[:16].decode("latin1").strip().rstrip("/")
            msize = int(h[48:58])
            if msize < 0:
                break
            after = stream.tell() + msize + (msize & 1)
            n = take(msize)
            if n:
                child(mname, stream.read(n), msize)
            stream.seek(after)
    else:
        try:
            tf = tarfile.open(fileobj=stream, mode="r|*")
            first = tf.next()
        except tarfile.TarError:
            first = None
        if first is not None:
            m = first
            with tf:
                while m is not None and budget.entries > 0 and budget.total > 0:
                    if m.isfile():
                        n = take(m.size)
                        if n:
                            child(m.name, tf.extractfile(m).read(n), m.size, m.mode)
                    m = tf.next()
        else:
            # не tar: одиночный сжатый файл
            opener = {b"\x1f\x8b": gzip.GzipFile, b"BZ": bz2.BZ2File, b"\xfd7": lzma.LZMAFile}.get(data[:2])
            if opener:
                stream.seek(0)
                f = opener(fileobj=stream) if opener is gzip.GzipFile else opener(stream)
                n = take(cfg["limit"])
                if n:
                    blob = f.read(n)
                    child(re.sub(r"\.(gz|bz2|xz)$", "", base), blob, len(blob))
    return found
