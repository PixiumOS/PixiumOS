"""Движок песочницы: подготовка файлов, выбор движка (podman/docker/bwrap), аргументы bubblewrap."""
import hashlib
import os
import shutil
import subprocess

from easyhelper_commands_data import COMMANDS
from easyhelper_config import APP_DIR
from easyhelper_i18n import L
from easyhelper_sandbox_config import DOCKERFILE, SHIM_APT, SHIM_SUDO, ZSHRC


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


def write_shims():
    """Создаёт обёртки sudo/apt/apt-get для режима bubblewrap."""
    d = APP_DIR / "bwrap-bin"
    d.mkdir(parents=True, exist_ok=True)
    for name, body in (("sudo", SHIM_SUDO), ("apt", SHIM_APT), ("apt-get", SHIM_APT)):
        p = d / name
        p.write_text(body, encoding="utf-8")
        p.chmod(0o755)
    return d


def prepare_files():
    """Записывает Dockerfile, zshrc, seed_history и passwd/group; возвращает (папка сборки, тег образа)."""
    ctx = APP_DIR / "build"
    ctx.mkdir(parents=True, exist_ok=True)
    seen, hist = set(), []
    for _, cmd, _, danger in COMMANDS:
        if "<" in cmd or danger or cmd in seen:
            continue
        seen.add(cmd)
        hist.append(cmd)
    seed = "\n".join(hist) + "\n"
    (ctx / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
    (ctx / "zshrc").write_text(ZSHRC, encoding="utf-8")
    (ctx / "seed_history").write_text(seed, encoding="utf-8")
    (APP_DIR / "passwd").write_text(
        "root:x:0:0:root:/root:/bin/sh\nuser:x:1000:1000:user:/home/user:/usr/bin/zsh\n"
        "nobody:x:65534:65534:nobody:/nonexistent:/usr/sbin/nologin\n", encoding="utf-8")
    (APP_DIR / "group").write_text("root:x:0:\nuser:x:1000:\nnogroup:x:65534:\n", encoding="utf-8")
    write_shims()
    h = hashlib.sha1((DOCKERFILE + ZSHRC + seed).encode()).hexdigest()[:8]
    return ctx, f"easyhelper-sandbox:{h}"


def detect_engine():
    """Находит рабочий движок: podman → docker → bwrap. None, если ничего нет."""
    for e in ("podman", "docker"):
        if shutil.which(e):
            try:
                if subprocess.run([e, "info"], capture_output=True, timeout=20).returncode == 0:
                    return e
            except Exception:
                pass
    return "bwrap" if shutil.which("bwrap") else None


def bwrap_argv():
    """Собирает командную строку bubblewrap. Возвращает (argv, используется ли zsh)."""
    zsh = shutil.which("zsh")
    zsh = os.path.realpath(zsh) if zsh else None
    use_zsh = bool(zsh and zsh.startswith("/usr/"))
    shell = [zsh] if use_zsh else ["/usr/bin/bash", "--noprofile", "--norc", "-i"]
    ctx = APP_DIR / "build"
    a = ["bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--uid", "1000", "--gid", "1000",
         "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin",
         "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
         "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/home/user",
         "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
         "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
         "--ro-bind-try", "/etc/ssl", "/etc/ssl",
         "--ro-bind-try", "/etc/resolv.conf", "/etc/resolv.conf",
         "--ro-bind-try", "/run/systemd/resolve", "/run/systemd/resolve",
         "--ro-bind-try", "/etc/hosts", "/etc/hosts",
         "--ro-bind", str(APP_DIR / "passwd"), "/etc/passwd", "--ro-bind", str(APP_DIR / "group"), "/etc/group",
         "--ro-bind", str(ctx / "zshrc"), "/home/user/.zshrc",
         "--ro-bind", str(ctx / "seed_history"), "/opt/easyhelper/seed_history",
         "--ro-bind", str(APP_DIR / "bwrap-bin"), "/opt/easyhelper/bin",
         "--ro-bind-try", "/etc/apt", "/etc/apt",
         "--ro-bind-try", "/var/lib/dpkg", "/var/lib/dpkg",
         "--ro-bind-try", "/var/lib/apt/lists", "/var/lib/apt/lists",
         "--ro-bind-try", "/var/cache/apt", "/var/cache/apt",
         "--setenv", "HOME", "/home/user", "--setenv", "USER", "user", "--setenv", "LANG", "C.UTF-8",
         "--setenv", "TERM", "xterm-256color", "--setenv", "COLORTERM", "truecolor",
         "--setenv", "PATH", "/opt/easyhelper/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
         "--setenv", "EH_MSG1A", os.environ.get("EH_MSG1A", ""),
         "--setenv", "EH_MSG1B", os.environ.get("EH_MSG1B", ""),
         "--setenv", "EH_MSG2", os.environ.get("EH_MSG2", ""),
         "--setenv", "EH_MSG3", os.environ.get("EH_MSG3", ""),
         "--setenv", "PS1", r"\[\e[35m\]sandbox\[\e[0m\]@easyhelper \w $ ",
         "--setenv", "PROMPT_COMMAND", r'printf "\033]0;sandbox:%s\007" "$PWD"',
         "--chdir", "/home/user"]
    return a + shell, use_zsh
