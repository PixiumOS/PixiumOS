#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EasyHelper — помощник новичка в PixiumOS."""
import easyhelper_fonts  # noqa: F401  (регистрирует шрифты)
import easyhelper_offline  # noqa: F401  (заполняет таблицы переводов)
from easyhelper_app import App


if __name__ == "__main__":
    App().run(None)
