"""GameMode: определение состояния демона."""
import os
import subprocess

from pixeltweak_config import GAMEMODE_CONF
from pixeltweak_utils import have


# Строка статуса для вкладки GameMode.
def gamemode_live_info() -> str:
    if not have("gamemoded"):
        return "gamemode не установлен (sudo apt install gamemode)"
    # gamemoded — не постоянная служба: его запускает игра/лаунчер (gamemoderun, libgamemode)
    # через D-Bus, и он завершается, когда игр не осталось. «inactive» — нормальное состояние.
    state = "не запущен — стартует по требованию вместе с игрой (gamemoderun)"
    try:
        r = subprocess.run(["gamemoded", "-s"], capture_output=True, text=True, timeout=2)
        out = (r.stdout or r.stderr).strip()
        low = out.lower()
        if r.returncode == 0 and out:
            # «inactive» проверяем раньше «active» (одна строка входит в другую)
            if "inactive" in low:
                state = "ожидание игры (сейчас ни одна игра не запущена — это нормально)"
            elif "active" in low:
                state = "активен (игра запущена через gamemode)"
            else:
                state = out[:80]
        # ненулевой код / пустой вывод: демон недоступен по D-Bus — оставляем «по требованию»
    except Exception:
        pass
    cfg_note = "конфиг найден" if os.path.exists(GAMEMODE_CONF) else "конфиг не создан (по умолчанию)"
    return f"Демон: {state} · {cfg_note}"
