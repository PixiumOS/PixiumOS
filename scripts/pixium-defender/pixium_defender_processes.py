#~ pixium_defender_processes.py: проверка процессов и ld.so.preload
#~ Ищет подозрительные процессы в /proc.
def check_processes():
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        p = "/proc/" + pid
        if int(pid) == os.getpid():
            continue
        try:
            if os.stat(p).st_uid != os.getuid() and os.getuid() != 0:
                continue
            exe = os.readlink(p + "/exe")
            with open(p + "/cmdline", "rb") as f:
                cmd = f.read(4096).replace(b"\0", b" ")
            with open(p + "/stat") as f:
                started = f.read().rsplit(")", 1)[1].split()[19]
        except (OSError, IndexError):
            continue
        reasons, score = [], 0
        real = exe.replace(" (deleted)", "")
        if real.startswith(TEMP_DIRS) and not real.startswith("/tmp/.mount_"):
            if exe.endswith(" (deleted)"):
                score, reasons = 75, [("p_deleted", "")]
            else:
                score, reasons = 45, [("p_tmp", "")]
        if re.search(rb"stratum\d?\+(tcp|ssl|tls)://", cmd):
            score, reasons = max(score, 75), reasons + [("miner", "")]
        if re.match(rb"\S*(ba|z|da)?sh\s+-i\b.*/dev/(tcp|udp)/|\S*\bn(c|cat)\s.*-e\s+/(usr/)?bin/", cmd):
            score, reasons = 95, reasons + [("revshell", "")]
        if score:
            found.append(dict(kind="process", path=real, pid=int(pid), started=started, level=level_of(score),
                              reasons=reasons, sha="proc:%s:%s" % (pid, started)))
    try:
        with open("/etc/ld.so.preload", "rb") as f:
            raw = f.read(4096)
        if re.sub(rb"(?m)#.*$", b"", raw).strip():
            digest = hashlib.sha256(raw).hexdigest()
            if digest not in load_json(ALLOW, {}):
                found.append(dict(kind="file", path="/etc/ld.so.preload", level=3, reasons=[("sys_preload", "")], sha=digest))
    except OSError:
        pass
    return found


