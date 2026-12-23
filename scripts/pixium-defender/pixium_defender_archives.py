#~ pixium_defender_archives.py: проверка внутри архивов
#~ Обходит zip/tar/ar с лимитами против архивных бомб.
def scan_archive(kind, stream, data, base, cfg, depth, budget):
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
            opener = {b"\x1f\x8b": gzip.GzipFile, b"BZ": bz2.BZ2File, b"\xfd7": lzma.LZMAFile}.get(data[:2])
            if opener:
                stream.seek(0)
                f = opener(fileobj=stream) if opener is gzip.GzipFile else opener(stream)
                n = take(cfg["limit"])
                if n:
                    blob = f.read(n)
                    child(re.sub(r"\.(gz|bz2|xz)$", "", base), blob, len(blob))
    return found


