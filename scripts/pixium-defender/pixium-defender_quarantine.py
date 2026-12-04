"""Команда quarantine: список файлов в карантине, восстановление и окончательное удаление."""
import os
import shutil

from pixium_defender_config import QUAR_DIR, ALLOW
from pixium_defender_utils import load_json, save_json, clean
from pixium_defender_i18n import L, tx


def quarantine(args):
    """quarantine [list | restore ID | delete ID]. Восстановленный файл сразу отмечается как безопасный."""
    items = {}
    try:
        for n in sorted(os.listdir(QUAR_DIR)):
            if n.endswith(".json"):
                items[n[:-5]] = load_json(os.path.join(QUAR_DIR, n), {})
    except OSError:
        pass
    if not args or args[0] == "list":
        if not items:
            print(L("Карантин пуст.", "Карантин порожній.", "Quarantine is empty."))
        for k, v in items.items():
            print(k, " ", clean(v.get("path", "?")))
        if items:
            print("\npixium-defender quarantine restore ID | delete ID")
        return 0
    if len(args) == 2 and args[0] in ("restore", "delete") and args[1] in items:
        meta = items[args[1]]
        blob = os.path.join(QUAR_DIR, args[1] + ".locked")
        word = L("Восстановить", "Відновити", "Restore") if args[0] == "restore" else L("Удалить навсегда", "Видалити назавжди", "Delete forever")
        try:
            if input("%s %s? [y/N] " % (word, clean(meta.get("path", "?")))).strip().lower() not in ("y", "yes", "д", "да", "т", "так"):
                return 1
            if args[0] == "restore":
                if os.path.lexists(meta["path"]):
                    print(L("На этом месте уже есть файл.", "На цьому місці вже є файл.", "A file already exists there."))
                    return 1
                os.makedirs(os.path.dirname(meta["path"]), exist_ok=True)
                os.chmod(blob, 0o600)
                shutil.move(blob, meta["path"])
                os.chmod(meta["path"], meta["mode"])
                a = load_json(ALLOW, {})
                a[meta["sha"]] = meta["path"]
                save_json(ALLOW, a)
            else:
                os.unlink(blob)
            os.unlink(os.path.join(QUAR_DIR, args[1] + ".json"))
            print("✓")
            return 0
        except (OSError, KeyError, EOFError) as e:
            print(tx("e_other"), e)
            return 1
    print("pixium-defender quarantine [list | restore ID | delete ID]")
    return 1
