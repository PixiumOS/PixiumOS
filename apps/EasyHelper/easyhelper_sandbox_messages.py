import os
from easyhelper_i18n import L


 
 
def apply_env_messages():
    """Сообщения приветствия песочницы (читаются из окружения в .zshrc)."""
    def esc(s):
        return s.replace("%", "%%")
 
    os.environ["EH_MSG1A"] = esc(L("🧪 Песочница EasyHelper", "🧪 EasyHelper sandbox", "🧪 EasyHelper 沙盒"))
    os.environ["EH_MSG1B"] = esc(L(" — это не ваша система, ломайте что хотите.",
                                   " — this is not your system, break whatever you like.",
                                   " —— 这不是你的系统，随便折腾。"))
    os.environ["EH_MSG2"] = esc(L("→ принимает подсказку, ↑/↓ — история, Tab — дополнение",
                                  "→ accepts the suggestion, ↑/↓ — history, Tab — completion",
                                  "→ 接受建议，↑/↓ — 历史记录，Tab — 补全"))
    os.environ["EH_MSG3"] = L(
        "[песочница] симуляция: настоящая система не меняется",
        "[sandbox] simulated — your real system is not changed",
        "[沙盒] 模拟执行——真实系统不会被更改")
