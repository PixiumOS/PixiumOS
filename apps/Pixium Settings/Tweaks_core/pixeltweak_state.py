"""Общее изменяемое состояние интерфейса и фоновых задач.
Один объект вместо набора global-переменных в разных модулях."""


class AppState:
    def __init__(self):
        self.toast_overlay = None   # Adw.ToastOverlay главного окна
        self.busy = False           # идёт ли root-задача
        self.action_buttons = []    # кнопки, блокируемые на время root-задачи
        self.cancel_btn = None      # кнопка «Отменить» в заголовке
        self.current_proc = None    # запущенный pkexec
        self.job_seq = 0            # номер задачи; смена номера = отмена предыдущей


state = AppState()
