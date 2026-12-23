#~ pixium_defender_actions.py: удаление, карантин, остановка процесса
# ══════════════════════════ ДЕЙСТВИЯ (только по кнопке) ══════════════════════════
def still_same(f):
    if not os.path.lexists(f["path"]):
        return "e_gone"
    try:
        return None if sha256_file(f["path"]) == f["sha"] else "e_changed"
    except PermissionError:
        return "e_perm"
    except OSError:
        return "e_changed"


#~ Выполняет действие, выбранное пользователем.
def act(f, what):
    """Возвращает (успех, ключ_сообщения, подробности)."""
    try:
        if what == "allow":
            a = load_json(ALLOW, {})
            a[f["sha"]] = f["path"]
            save_json(ALLOW, a)
            return True, "done_allow", ""
        if what == "kill":
            with open("/proc/%d/stat" % f["pid"]) as s:
                if s.read().rsplit(")", 1)[1].split()[19] != f["started"]:
                    return False, "e_changed", ""
            os.kill(f["pid"], signal.SIGKILL)
            log("stopped process %d %s" % (f["pid"], f["path"]))
            return True, "done_kill", ""
        err = still_same(f)
        if err:
            return False, err, ""
        if what == "delete":
            os.unlink(f["path"])
            log("deleted by user: " + f["path"])
            return True, "done_del", ""
        if what == "quarantine":
            if not os.access(os.path.dirname(f["path"]), os.W_OK):
                return False, "e_perm", ""
            os.makedirs(QUAR_DIR, mode=0o700, exist_ok=True)
            qid = "%s-%s" % (time.strftime("%Y%m%d%H%M%S"), f["sha"][:8])
            dst = os.path.join(QUAR_DIR, qid + ".locked")
            mode = stat.S_IMODE(os.lstat(f["path"]).st_mode)
            shutil.move(f["path"], dst)
            os.chmod(dst, 0)
            save_json(os.path.join(QUAR_DIR, qid + ".json"), dict(path=f["path"], mode=mode, sha=f["sha"]))
            log("quarantined: " + f["path"])
            return True, "done_quar", ""
    except FileNotFoundError:
        return False, "e_gone", ""
    except ProcessLookupError:
        return False, "e_gone", ""
    except PermissionError:
        return False, "e_perm", ""
    except OSError as e:
        return False, "e_other", str(e)
    return False, "e_other", what


