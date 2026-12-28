# PixelTweak: одноразовая установка помощника (запускается от root через pkexec).
import json, os, sys, tempfile
for f in json.load(sys.stdin):
    if f.get("keep_existing") and os.path.exists(f["path"]):
        continue
    d = os.path.dirname(f["path"])
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".pixeltweak-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f["content"])
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(tmp, f["mode"])
    os.chown(tmp, 0, 0)
    os.replace(tmp, f["path"])
