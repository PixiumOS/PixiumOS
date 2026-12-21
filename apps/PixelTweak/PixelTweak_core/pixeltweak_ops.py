"""Описание операций для помощника и разбор его отчёта (без GTK и процессов)."""


# Конструкторы шагов: W — запись, R — восстановление, D — удаление, C — команда
def W(path, content, only_if_missing=False):
    return {"op": "write", "path": path, "content": content, "only_if_missing": only_if_missing}
 
 
def R(path, mode):
    return {"op": "restore", "path": path, "mode": mode}
 
 
def D(path):
    return {"op": "remove", "path": path}
 
 
def C(cmd, **flags):
    op = {"op": "cmd", "cmd": cmd}
    op.update(flags)
    return op


def job_timeout(ops: list) -> int:
    """180 с на ввод пароля + сумма таймаутов команд (иначе клиент оборвётся раньше helper'а)."""
    total = 180
    for op in ops:
        if op.get("op") == "cmd":
            try:
                total += min(int(op.get("timeout", 60)), 300)
            except (TypeError, ValueError):
                total += 60
    return total


# Сводит ответ помощника в одно сообщение для пользователя.
def summarize(res: dict):
    """(успех?, краткий текст ошибки)."""
    if res["status"] == "cancel":
        return False, "отменено (пароль не введён)"
    if res["status"] == "error":
        return False, res.get("error", "неизвестная ошибка")
    results = res["results"]
    bad = [r for r in results if not r.get("ok")]
    if not bad:
        return True, ""
    done_n = sum(1 for r in results if r.get("ok") and not r.get("skipped"))
    parts = [f"{r['step']}: {r['msg']}" if r.get("msg") else r["step"] for r in bad]
    return False, f"выполнено {done_n} из {len(results)}; не удалось: " + "; ".join(parts)
