#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Перевод всплывающих сообщений и диалогов.

Подменяет функции ядра core.ask и core.toast обёртками, которые сначала
переводят текст. Подмена выполняется при импорте модуля.
"""
from pixeltweak_bootstrap import core
from gi.repository import Adw  # noqa: E402

from pixeltweak_i18n_engine import tr

_orig_ask = core.ask


def ask(parent, heading, body, options, on_choice, extra=None, cancel_label="Отмена"):
    """Диалог ядра с переведёнными заголовком, текстом и кнопками."""
    opts = [(rid, tr(label), destructive) for rid, label, destructive in options]
    _orig_ask(parent, tr(heading), tr(body), opts, on_choice, extra, tr(cancel_label))


def toast(text: str, details: bool = False):
    """Всплывающее уведомление с переводом; с details — кнопка «Подробности» (журнал)."""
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
