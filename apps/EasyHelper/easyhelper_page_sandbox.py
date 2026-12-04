"""Страница «Песочница»: терминал VTE с изолированной средой (podman/docker/bubblewrap)."""
import os
import signal
import subprocess
import threading

from easyhelper_config import CONTAINER
from easyhelper_gi import GLib, Gtk, Vte
from easyhelper_i18n import L
from easyhelper_sandbox_config import BOOT_SCRIPT
from easyhelper_sandbox_core import apply_env_messages, bwrap_argv, detect_engine, prepare_files
from easyhelper_vte_helpers import spawn, style_terminal, term_feed_child, term_feed_text


class SandboxPage(Gtk.Box):
    """Страница НЕ закрашена: сквозь терминал виден рабочий стол.
    Полоса статуса сверху и подсказка снизу закрашены непрозрачно."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.engine = None
        self.started = False
        self.ready = False
        self.alive = False
        self.suppress_exit = False
        self.pending = []
        self.pid = None

        bar = Gtk.Box(spacing=8, css_classes=["opaque-bg", "pad-bar"])
        self.status = Gtk.Label(xalign=0, hexpand=True, wrap=True, css_classes=["dim"],
                                label=L("Песочница запустится при открытии вкладки.",
                                        "The sandbox will start when you open this tab.",
                                        "打开此标签页时将启动沙盒。"))
        restart = Gtk.Button(label=L("↻ Новая сессия", "↻ New session", "↻ 新会话"), css_classes=["ghost-btn"])
        restart.connect("clicked", lambda *_: self.restart())
        bar.append(self.status)
        bar.append(restart)
        self.append(bar)

        self.term = Vte.Terminal()
        style_terminal(self.term)
        self.term.connect("window-title-changed", self.on_title)
        self.term.connect("child-exited", self.on_exit)
        frame = Gtk.ScrolledWindow(vexpand=True, css_classes=["terminal-frame"])
        frame.set_child(self.term)
        self.append(frame)

        self.append(Gtk.Label(
            xalign=0, wrap=True, css_classes=["dim", "opaque-bg", "pad-bar"],
            label=L("Копировать/вставить: Ctrl+Shift+C / Ctrl+Shift+V. Это изолированная среда — "
                    "системные службы (systemctl, ufw) и реальные диски здесь не работают.",
                    "Copy/paste: Ctrl+Shift+C / Ctrl+Shift+V. This is an isolated environment — "
                    "system services (systemctl, ufw) and real disks do not work here.",
                    "复制/粘贴：Ctrl+Shift+C / Ctrl+Shift+V。这是隔离环境——"
                    "系统服务（systemctl、ufw）和真实磁盘在这里无法使用。")))

    # --- запуск
    def start(self):
        """Запускает подготовку песочницы (один раз за сессию)."""
        if self.started:
            return
        self.started = True
        self.ready = False
        self.status.set_text(L("⏳ Подготавливаю песочницу…", "⏳ Preparing the sandbox…", "⏳ 正在准备沙盒…"))
        threading.Thread(target=self._detect, daemon=True).start()

    def _detect(self):
        """Фоновый поток: готовит файлы и определяет движок."""
        try:
            ctx, image = prepare_files()
            eng = detect_engine()
        except Exception as e:  # noqa
            ctx, image, eng = None, None, None
            print(e)
        GLib.idle_add(self._spawn, eng, ctx, image)

    def _spawn(self, eng, ctx, image):
        """UI-поток: запускает терминальный процесс выбранным движком."""
        self.engine = eng
        apply_env_messages()
        if eng is None:
            self.status.set_text(L("❌ Нет podman / docker / bubblewrap.",
                                   "❌ No podman / docker / bubblewrap found.",
                                   "❌ 未找到 podman / docker / bubblewrap。"))
            cmds = ("\n\n  sudo apt install podman            "
                    + L("(лучший вариант, полноценный Ubuntu)", "(best option, a full Ubuntu)",
                        "（最佳选择，完整的 Ubuntu）")
                    + "\n  sudo apt install bubblewrap zsh zsh-autosuggestions zsh-syntax-highlighting\n\n")
            term_feed_text(self.term,
                           L("Для песочницы установите один из движков:",
                             "To use the sandbox, install one of the engines:",
                             "要使用沙盒，请安装以下任一引擎：")
                           + cmds
                           + L("и нажмите «Новая сессия».", "and press “New session”.", "然后点击“新会话”。")
                           + "\n")
            return False
        if eng == "bwrap":
            argv, use_zsh = bwrap_argv()
            self.status.set_text(
                L("🧪 Режим bubblewrap (лёгкая изоляция, без apt install)",
                  "🧪 bubblewrap mode (light isolation, no apt install)",
                  "🧪 bubblewrap 模式（轻量隔离，无需 apt install）")
                + ("" if use_zsh else L(" · zsh не найден, используется bash",
                                        " · zsh not found, using bash",
                                        " · 未找到 zsh，使用 bash")))
        else:
            msg1 = L("⏳ Первый запуск: собираю образ песочницы (нужен интернет, 2–6 минут)…",
                     "⏳ First run: building the sandbox image (internet required, 2–6 minutes)…",
                     "⏳ 首次运行：正在构建沙盒镜像（需要联网，约 2–6 分钟）…")
            msg2 = L("❌ Не удалось собрать образ.", "❌ Failed to build the image.", "❌ 镜像构建失败。")
            msg3 = L("Нажмите любую клавишу…", "Press any key…", "按任意键继续…")
            argv = ["bash", "-c", BOOT_SCRIPT, "easyhelper", eng, image, str(ctx), CONTAINER, msg1, msg2, msg3]
            self.status.set_text(L(
                "🧪 Контейнер Ubuntu 24.04 через {eng} · изменения исчезают после сессии",
                "🧪 Ubuntu 24.04 container via {eng} · changes disappear after the session",
                "🧪 通过 {eng} 运行的 Ubuntu 24.04 容器 · 会话结束后更改将消失").format(eng=eng))
        self.alive = True
        spawn(self.term, argv, on_pid=lambda p: setattr(self, "pid", p))
        return False

    def restart(self):
        """Завершает текущую сессию и запускает новую."""
        if self.alive and self.pid:
            self.suppress_exit = True
            try:
                os.kill(self.pid, signal.SIGHUP)
            except Exception:
                self.suppress_exit = False
        self.term.reset(True, True)
        self.started = False
        self.pending.clear()
        self.start()

    def shutdown(self):
        """Удаляет контейнер при закрытии окна (для podman/docker)."""
        if self.engine in ("podman", "docker"):
            subprocess.Popen([self.engine, "rm", "-f", CONTAINER], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)

    # --- события
    def on_title(self, term):
        """Заголовок «sandbox…» = приглашение готово; отправляем накопленные команды."""
        title = term.get_window_title() or ""
        if title.startswith("sandbox") and not self.ready:
            self.ready = True
            self.status.set_text(self.status.get_text().replace("⏳", "✔"))
            data, self.pending = self.pending, []
            for d in data:
                GLib.timeout_add(300, lambda d=d: (term_feed_child(self.term, d), False)[1])

    def on_exit(self, *_):
        """Процесс завершился: показываем подсказку про новую сессию."""
        self.alive = False
        if self.suppress_exit:
            self.suppress_exit = False
            return
        self.ready = False
        self.started = False
        term_feed_text(self.term, L("\n[Сессия завершена — нажмите «↻ Новая сессия»]\n",
                                    "\n[Session ended — press “↻ New session”]\n",
                                    "\n[会话已结束——请点击“↻ 新会话”]\n"))

    def send(self, cmd):
        """Отправляет команду в песочницу (если приглашение ещё не готово — ставит в очередь)."""
        self.start()
        data = (cmd + "\n").encode()
        if self.ready:
            term_feed_child(self.term, data)
        else:
            self.pending.append(data)
        self.term.grab_focus()
