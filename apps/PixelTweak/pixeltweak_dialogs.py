# -*- coding: utf-8 -*-
"""Переведённые диалоги и тосты.

При импорте подменяет core.ask и core.toast.
"""
import re

from pixeltweak_bootstrap import core
from gi.repository import Adw
from pixeltweak_i18n import tr


# ── Перевод всплывающих сообщений и диалогов (подмена функций ядра)
_orig_ask = core.ask


_CACHE_ROLLBACK_NOTE = ("Откат затрагивает только drop-in 99-pixeltweak.conf. "
                        "Скрипт /usr/share/cacheclean/cacheclean.sh и чужие drop-in'ы не изменяются.")
_CACHE_WORDS = re.compile(r"cache|кэш|кеш", re.I)


def _is_cache_rollback(heading, body):
    """Диалог отката страницы Cache, в тексте которого ещё нет пояснения про cacheclean.sh."""
    return (heading.startswith("Откатить")
            and bool(_CACHE_WORDS.search(heading + " " + body))
            and "cacheclean.sh" not in body)


def ask(parent, heading, body, options, on_choice, extra=None, cancel_label="Отмена"):
    opts = [(rid, tr(label), destructive) for rid, label, destructive in options]
    body_t = tr(body)
    if _is_cache_rollback(heading, body):
        # Явно говорим, что откат не трогает пользовательский cacheclean.sh и чужие drop-in'ы.
        body_t = (body_t + "\n\n" + tr(_CACHE_ROLLBACK_NOTE)).strip()
    _orig_ask(parent, tr(heading), body_t, opts, on_choice, extra, tr(cancel_label))


def toast(text: str, details: bool = False):
    overlay = core._toast_overlay
    if overlay is None:
        return
    t = Adw.Toast.new(tr(text)[:200])
    if hasattr(t, "set_use_markup"):
        t.set_use_markup(False)
    if details:
        t.set_button_label(tr("Подробности"))
        t.set_action_name("win.show-log")
        t.set_timeout(10)
    overlay.add_toast(t)


core.ask = ask
core.toast = toast
