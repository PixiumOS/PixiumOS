"""Таблицы переводов, встроенные в код: TR (строки-ключи), PH (плейсхолдеры), DESC_TR (описания команд).

Ключ — русский оригинал; значение — (английский, китайский).
Остальные языки берутся из офлайн-таблиц (easyhelper_offline_data).
"""

TR = {
    # категории команд
    "Обновление системы (APT)": ("System updates (APT)", "系统更新 (APT)"),
    "Snap / Flatpak / dpkg": ("Snap / Flatpak / dpkg", "Snap / Flatpak / dpkg"),
    "Файлы и папки": ("Files and folders", "文件和文件夹"),
    "Информация о системе": ("System information", "系统信息"),
    "Процессы и службы": ("Processes and services", "进程和服务"),
    "CacheClean (вкл/выкл)": ("CacheClean (on/off)", "CacheClean（开/关）"),
    "Полезное": ("Useful tips", "实用技巧"),
    # названия разделов горячих клавиш
    "🪟 Окна и рабочие столы": ("🪟 Windows and workspaces", "🪟 窗口和工作区"),
    "🐚 GNOME Shell": ("🐚 GNOME Shell", "🐚 GNOME Shell"),
    "🧱 Mutter: мозаика и мониторы": ("🧱 Mutter: tiling and monitors", "🧱 Mutter：平铺与显示器"),
    "🌊 Wayland": ("🌊 Wayland", "🌊 Wayland"),
    "🎛 Система и мультимедиа": ("🎛 System and multimedia", "🎛 系统和多媒体"),
    "⚓ Док": ("⚓ Dock", "⚓ 程序坞"),
    "⭐ Ваши собственные сочетания": ("⭐ Your custom shortcuts", "⭐ 你的自定义快捷键"),
    "💻 Терминал и командная строка": ("💻 Terminal and command line", "💻 终端和命令行"),
    "📝 Общие для программ": ("📝 Common to all apps", "📝 通用应用快捷键"),
    "Без названия": ("Untitled", "未命名"),
    # клавиши дока и шаблоны
    "Показать док (фокус на док)": ("Show the dock (focus the dock)", "显示程序坞（聚焦程序坞）"),
    "Запустить приложение из дока по номеру (Super+1 … Super+9)":
        ("Launch app from the dock by number (Super+1 … Super+9)", "按序号启动程序坞中的应用 (Super+1 … Super+9)"),
    "Перейти на рабочий стол {}": ("Go to workspace {}", "切换到工作区 {}"),
    "Переместить окно на рабочий стол {}": ("Move window to workspace {}", "将窗口移到工作区 {}"),
    "Открыть приложение №{} из дока": ("Open app #{} from the dock", "打开程序坞中的第 {} 个应用"),
    "(отпустить)": ("(release)", "(松开)"),
    "` (над Tab)": ("` (above Tab)", "` (Tab 上方)"),
    # терминал
    "Скопировать в терминале": ("Copy in terminal", "在终端中复制"),
    "Вставить в терминале": ("Paste in terminal", "在终端中粘贴"),
    "Новая вкладка терминала": ("New terminal tab", "新建终端标签页"),
    "Новое окно терминала": ("New terminal window", "新建终端窗口"),
    "Прервать запущенную команду": ("Interrupt the running command", "中断正在运行的命令"),
    "Конец ввода / выйти из терминала": ("End of input / exit the terminal", "输入结束 / 退出终端"),
    "Очистить экран": ("Clear the screen", "清屏"),
    "Поиск по истории команд": ("Search command history", "搜索命令历史"),
    "В начало строки": ("Jump to start of line", "跳到行首"),
    "В конец строки": ("Jump to end of line", "跳到行尾"),
    "Удалить всё слева от курсора": ("Delete everything left of the cursor", "删除光标左侧所有内容"),
    "Удалить всё справа от курсора": ("Delete everything right of the cursor", "删除光标右侧所有内容"),
    "Удалить слово слева": ("Delete the word on the left", "删除左侧的一个单词"),
    "Автодополнение имён и команд": ("Autocomplete names and commands", "自动补全名称和命令"),
    "Приостановить программу (вернуть: fg)": ("Suspend the program (resume with: fg)", "暂停程序（用 fg 恢复）"),
    "Последний аргумент предыдущей команды": ("Last argument of the previous command", "上一条命令的最后一个参数"),
    # общие
    "Копировать": ("Copy", "复制"),
    "Вставить": ("Paste", "粘贴"),
    "Вырезать": ("Cut", "剪切"),
    "Отменить действие": ("Undo", "撤销"),
    "Выделить всё": ("Select all", "全选"),
    "Поиск на странице / в файле": ("Find on page / in file", "在页面/文件中查找"),
    "Сохранить": ("Save", "保存"),
    "Новая вкладка в браузере": ("New browser tab", "新建浏览器标签页"),
    "Закрыть вкладку": ("Close tab", "关闭标签页"),
}

# Переводы «плейсхолдеров» в командах: <пакет> → <package> / <软件包>
PH = {
    "пакет": ("package", "软件包"), "слово": ("word", "关键词"), "файл.deb": ("file.deb", "文件.deb"),
    "имя": ("name", "名称"), "папка": ("folder", "文件夹"), "откуда": ("from", "源"),
    "куда": ("to", "目标"), "файл": ("file", "文件"), "текст": ("text", "文本"),
    "архив.tar.gz": ("archive.tar.gz", "压缩包.tar.gz"), "цель": ("target", "目标"),
    "ссылка": ("link", "链接"), "PID": ("PID", "PID"), "сервис": ("service", "服务"),
    "команда": ("command", "命令"),
}

# Описания команд: ключ — команда (русский оригинал), значение — (en, zh)
DESC_TR = {
    "sudo apt update": (
        "Refreshes the LIST of available packages from the repositories. It doesn't change any programs — it just checks what's new.",
        "从软件源刷新可用软件包的列表。不会改动任何程序——只是“看看有什么新东西”。"),
    "sudo apt upgrade": (
        "Installs newer versions of already installed programs. Doesn't remove or add anything — a safe update.",
        "安装已安装程序的新版本。不会删除或新增任何软件包——安全的更新方式。"),
    "sudo apt full-upgrade": (
        "Full upgrade: may remove old and install new packages when needed to update (for example, a new kernel).",
        "完整升级：为完成升级，必要时会删除旧软件包并安装新软件包（例如新内核）。"),
    "sudo apt dist-upgrade": (
        "Old name of full-upgrade. Smartly resolves dependencies, upgrading the whole system.",
        "full-upgrade 的旧名称。智能处理依赖关系，升级整个系统。"),
    "sudo apt install <пакет>": (
        "Installs a program by package name. For example: sudo apt install vlc",
        "按软件包名称安装程序。例如：sudo apt install vlc"),
    "sudo apt remove <пакет>": (
        "Removes a program but keeps its configuration files.", "卸载程序，但保留其配置文件。"),
    "sudo apt purge <пакет>": (
        "Removes a program TOGETHER with its settings.", "卸载程序并同时删除其配置。"),
    "sudo apt autoremove": (
        "Removes “orphaned” packages that were installed as dependencies and are no longer needed.",
        "删除作为依赖安装、现已不再需要的“孤立”软件包。"),
    "sudo apt autoclean": (
        "Cleans the cache of downloaded .deb files that are now outdated.", "清理已过时的已下载 .deb 文件缓存。"),
    "sudo apt clean": (
        "Completely clears the downloaded package cache — frees disk space.", "彻底清空已下载软件包的缓存——释放磁盘空间。"),
    "apt search <слово>": (
        "Searches packages by a word in the name and description.", "按名称和描述中的关键词搜索软件包。"),
    "apt show <пакет>": (
        "Shows detailed package information: version, size, description.", "显示软件包详细信息：版本、大小、描述。"),
    "apt list --installed": ("List of all installed packages.", "所有已安装软件包的列表。"),
    "apt list --upgradable": (
        "Which packages can be upgraded (after apt update).", "哪些软件包可以升级（需先执行 apt update）。"),
    "sudo apt --fix-broken install": (
        "Tries to fix broken dependencies after a failed installation.", "尝试修复安装失败后损坏的依赖关系。"),
    "snap list": ("List of programs installed via Snap.", "通过 Snap 安装的程序列表。"),
    "sudo snap install <пакет>": ("Install a program from the Snap Store.", "从 Snap Store 安装程序。"),
    "sudo snap refresh": ("Update all snap programs.", "更新所有 snap 程序。"),
    "flatpak list": ("List of Flatpak programs.", "Flatpak 程序列表。"),
    "flatpak update": ("Update all Flatpak programs.", "更新所有 Flatpak 程序。"),
    "sudo dpkg -i <файл.deb>": ("Install a downloaded .deb file manually.", "手动安装已下载的 .deb 文件。"),
    "dpkg -l | grep <имя>": (
        "Check whether a package with this name is installed.", "检查是否已安装该名称的软件包。"),
    "pwd": ("Show which folder you are currently in.", "显示当前所在的文件夹。"),
    "ls -la": (
        "List files (including hidden) with permissions, size and date.", "列出文件（包括隐藏文件）及其权限、大小和日期。"),
    "cd <папка>": (
        "Go to a folder. “cd ..” goes up one level, “cd ~” goes home.", "进入文件夹。“cd ..”返回上一级，“cd ~”回到主目录。"),
    "mkdir -p <папка>": (
        "Create a folder (and all parent folders if they don't exist).", "创建文件夹（若父文件夹不存在则一并创建）。"),
    "touch <файл>": ("Create an empty file or update the modification time.", "创建空文件或更新修改时间。"),
    "cp -r <откуда> <куда>": ("Copy a file or folder (-r means recursive).", "复制文件或文件夹（-r 表示递归）。"),
    "mv <откуда> <куда>": ("Move or rename a file/folder.", "移动或重命名文件/文件夹。"),
    "rm <файл>": (
        "Delete a file. It does NOT go to the trash — it is gone forever!", "删除文件。不会进入回收站——将永久删除！"),
    "rm -r <папка>": (
        "Delete a folder with all its contents. Forever! Double-check the path.", "删除文件夹及其全部内容。永久删除！请务必再三确认路径。"),
    "cat <файл>": ("Print the file contents to the terminal.", "在终端中输出文件内容。"),
    "less <файл>": ("Read a file page by page (q — quit, / — search).", "分页阅读文件（q 退出，/ 搜索）。"),
    "tail -f <файл>": (
        "Follow the end of a file in real time (handy for logs).", "实时跟踪文件末尾（查看日志很方便）。"),
    "nano <файл>": (
        "A simple text editor in the terminal (Ctrl+O — save, Ctrl+X — exit).",
        "终端中的简易文本编辑器（Ctrl+O 保存，Ctrl+X 退出）。"),
    'find ~ -name "<имя>"': ("Find a file by name in the home folder.", "在主目录中按名称查找文件。"),
    'grep -rn "<текст>" .': ("Find text inside files of the current folder.", "在当前文件夹的文件内容中查找文本。"),
    "du -sh *": (
        "Size of each file and folder in the current directory.", "当前目录中每个文件和文件夹的大小。"),
    "chmod +x <файл>": ("Allow the file to be run as a program.", "允许将文件作为程序运行。"),
    "sudo chown $USER:$USER <файл>": ("Make yourself the owner of the file.", "将你自己设为该文件的所有者。"),
    "tar -czf <архив.tar.gz> <папка>": ("Pack a folder into a tar.gz archive.", "将文件夹打包为 tar.gz 压缩包。"),
    "tar -xzf <архив.tar.gz>": ("Unpack a tar.gz archive.", "解压 tar.gz 压缩包。"),
    "ln -s <цель> <ссылка>": ("Create a symbolic link (like a shortcut).", "创建符号链接（类似快捷方式）。"),
    "uname -a": ("Kernel version and architecture.", "内核版本和架构。"),
    "lsb_release -a": ("Which system version is installed.", "已安装的系统版本。"),
    "hostnamectl": ("Computer name, OS, kernel, virtualization.", "计算机名称、操作系统、内核、虚拟化信息。"),
    "uptime": (
        "How long the system has been running and the load average.", "系统已运行多长时间及平均负载。"),
    "whoami": ("Which user you are working as.", "你当前使用的用户名。"),
    "df -h": ("Free and used space on disks.", "磁盘的可用和已用空间。"),
    "free -h": ("RAM and swap usage.", "内存和交换空间使用情况。"),
    "lscpu": ("Processor information.", "处理器信息。"),
    "lsblk": ("Tree of disks and partitions.", "磁盘和分区树。"),
    "lspci": (
        "List of PCI devices (graphics card, network, etc.).", "PCI 设备列表（显卡、网卡等）。"),
    "lsusb": ("List of connected USB devices.", "已连接的 USB 设备列表。"),
    "ip a": ("Network interfaces and IP addresses.", "网络接口和 IP 地址。"),
    "ping -c 4 8.8.8.8": ("Check the internet connection (4 packets).", "检查网络连接（发送 4 个数据包）。"),
    "ss -tulpn": (
        "Which programs listen on which network ports.", "哪些程序在监听哪些网络端口。"),
    "top": ("Process monitor (q — quit).", "进程监视器（q 退出）。"),
    "htop": (
        "A friendlier process monitor (sudo apt install htop).", "更友好的进程监视器（sudo apt install htop）。"),
    "ps aux | grep <имя>": ("Find a running process by name.", "按名称查找正在运行的进程。"),
    "kill <PID>": (
        "End a process by its number. kill -9 — forcibly.", "按编号结束进程。kill -9 为强制结束。"),
    "killall <имя>": ("End all processes with this name.", "结束所有同名进程。"),
    "systemctl status <сервис>": (
        "Service status (for example: ssh, NetworkManager).", "服务状态（例如：ssh、NetworkManager）。"),
    "sudo systemctl restart <сервис>": ("Restart a service.", "重启服务。"),
    "systemctl --failed": ("Show services that failed to start.", "显示启动失败的服务。"),
    "journalctl -xe": (
        "Latest system messages with explanations (for finding errors).", "最新的系统消息及说明（用于排查错误）。"),
    "journalctl -b -p err": ("Only errors since the last boot.", "仅显示自上次启动以来的错误。"),
    "dmesg | tail": (
        "Latest kernel messages (drivers, USB, disks).", "最新的内核消息（驱动、USB、磁盘）。"),
    "sudo reboot": ("Reboot the computer.", "重启计算机。"),
    "sudo shutdown now": ("Shut down the computer immediately.", "立即关闭计算机。"),
    "sudo chmod -x /usr/share/cacheclean/cacheclean.sh": (
        "DISABLES the cache cleaning script: the file's execute permission is removed. The file itself stays in "
        "place and is not deleted, so you can enable it again with the command below.",
        "禁用缓存清理脚本：移除该文件的执行权限。文件本身保留在原处，不会被删除，因此可以用下面的命令重新启用。"),
    "sudo chmod +x /usr/share/cacheclean/cacheclean.sh": (
        "ENABLES the cache cleaning script again: restores the execute permission. This is the pair of the "
        "command above.",
        "重新启用缓存清理脚本：恢复执行权限。这是上一条命令的配套命令。"),
    "history": ("History of your commands. Ctrl+R — search it.", "你的命令历史。Ctrl+R 可搜索。"),
    "man <команда>": ("Manual for a command (q — quit).", "命令的手册（q 退出）。"),
    "<команда> --help": ("A short hint for a command.", "命令的简短帮助。"),
    "sudo !!": ("Repeat the previous command with sudo.", "用 sudo 重新执行上一条命令。"),
    "which <команда>": ("Where a program is located.", "程序所在的位置。"),
    "echo $PATH": (
        "List of folders where the system looks for programs.", "系统查找程序的文件夹列表。"),
    "clear": ("Clear the terminal screen (Ctrl+L).", "清除终端屏幕（Ctrl+L）。"),
    "sudo ufw status": ("Firewall status.", "防火墙状态。"),
    "sudo ufw enable": ("Enable the firewall.", "启用防火墙。"),
    "gsettings list-recursively org.gnome.desktop.wm.keybindings": (
        "Show all GNOME window-management keyboard shortcuts.", "显示 GNOME 所有窗口管理键盘快捷键。"),
}
