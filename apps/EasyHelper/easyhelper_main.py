#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EasyHelper — помощник новичка в PixiumOS. Точка входа."""
from easyhelper_app import App
from easyhelper_fonts import register_local_fonts
from easyhelper_i18n import reg_rows, set_lang
from easyhelper_offline_data import OFFLINE_ROWS
from easyhelper_settings import load_lang


def main():
    """Подключает шрифты, загружает язык и офлайн-таблицы, запускает приложение."""
    register_local_fonts()
    set_lang(load_lang())
    reg_rows(OFFLINE_ROWS)
    App().run(None)


if __name__ == "__main__":
    main()
