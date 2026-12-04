"""
Общее изменяемое состояние приложения.
Заменяет прежние модульные глобальные переменные: при разбиении на файлы
`from x import _busy` копировал бы значение, поэтому состояние живёт в одном объекте.
"""


class AppState:
    def __init__(self):
        self.toast_overlay = None   # Adw.ToastOverlay главного окна
        self.busy = False           # выполняется root-задача
        self.action_buttons = []    # кнопки, блокируемые на время root-задач
        self.cancel_btn = None      # кнопка «Отменить» в заголовке окна
        self.current_proc = None    # текущий процесс pkexec
        self.job_seq = 0            # номер задачи (для отмены устаревших)


state = AppState()
