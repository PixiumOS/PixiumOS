#!/usr/bin/env python3
"""Pixium Settings: точка входа (обычный запуск, --share, --uninstall-helper)."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import locale
import os
import sys
from pixium_sharing import serve
from pixium_tweaks_core import core
from pixium_app import App

# Порядок импорта повторяет порядок выполнения в исходном файле.
import pixium_bootstrap  # noqa: F401
import pixium_i18n  # noqa: F401
import pixium_backend  # noqa: F401
import pixium_utils  # noqa: F401
import pixium_widgets  # noqa: F401
import pixium_constants  # noqa: F401
import pixium_page_sound  # noqa: F401
import pixium_page_power  # noqa: F401
import pixium_page_appearance  # noqa: F401
import pixium_page_apps  # noqa: F401
import pixium_page_privacy  # noqa: F401
import pixium_page_input  # noqa: F401
import pixium_page_system  # noqa: F401
import pixium_page_displays  # noqa: F401
import pixium_page_accounts  # noqa: F401
import pixium_page_extras  # noqa: F401
import pixium_shortcuts  # noqa: F401
import pixium_dbus  # noqa: F401
import pixium_page_network  # noqa: F401
import pixium_page_bluetooth  # noqa: F401
import pixium_page_printers  # noqa: F401
import pixium_page_color  # noqa: F401
import pixium_sharing  # noqa: F401
import pixium_i18n_data  # noqa: F401
import pixium_eh_config  # noqa: F401
import pixium_eh_i18n  # noqa: F401
import pixium_eh_i18n_tables  # noqa: F401
import pixium_eh_styles  # noqa: F401
import pixium_eh_data  # noqa: F401
import pixium_eh_analyzer  # noqa: F401
import pixium_eh_sandbox_scripts  # noqa: F401
import pixium_eh_sandbox  # noqa: F401
import pixium_eh_terminal  # noqa: F401
import pixium_eh_widgets  # noqa: F401
import pixium_eh_page_shortcuts  # noqa: F401
import pixium_eh_commands_data  # noqa: F401
import pixium_eh_page_commands  # noqa: F401
import pixium_eh_page_journal  # noqa: F401
import pixium_eh_page_sandbox  # noqa: F401
import pixium_eh_dialogs  # noqa: F401
import pixium_eh_i18n_offline  # noqa: F401
import pixium_eh_view  # noqa: F401
import pixium_tweaks_i18n_data  # noqa: F401
import pixium_tweaks_i18n  # noqa: F401
import pixium_tweaks_core  # noqa: F401
import pixium_tweaks_styles  # noqa: F401
import pixium_tweaks_localize  # noqa: F401
import pixium_tweaks_view  # noqa: F401
import pixium_subapp_css  # noqa: F401
import pixium_cacheclean  # noqa: F401
import pixium_window  # noqa: F401
import pixium_theme  # noqa: F401
import pixium_app  # noqa: F401


if __name__ == "__main__":
    if "--share" in sys.argv:
        sys.exit(serve())
    if "--uninstall-helper" in sys.argv and core is not None:
        if os.path.exists(core.HELPER_PATH):
            res = core.run_root([{"op": "uninstall_helper"}])
            ok, msg = core.summarize(res)
            print("Помощник удалён." if ok else f"Ошибка: {msg}")
            sys.exit(0 if ok else 1)
        print("Помощник не установлен.")
        sys.exit(0)
    locale.setlocale(locale.LC_ALL, "")
    App().run(None)
