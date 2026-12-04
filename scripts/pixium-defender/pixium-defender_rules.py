"""Сигнатуры и эвристические правила: шаблоны опасного кода, типы файлов и профили сканирования."""
import re

# Тестовая строка собирается из частей, чтобы антивирусы не ругались на сам этот файл.
EICAR = (r"X5O!P%@AP[4\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-" + "ANTIVIRUS-TEST-FILE!$H+H*").encode()


def rx(p):
    """Байтовый регэксп без учёта регистра, многострочный."""
    return re.compile(p.encode(), re.I | re.M)


# (ключ, баллы, список шаблонов: достаточно любого)
SCRIPT_RULES = [
    ("revshell", 95, [rx(r"(ba|z)?sh\s+-i\s*[0-9]?>&\s*/dev/(tcp|udp)/"),
                      rx(r"/dev/(tcp|udp)/[^\s/]+/\d+\s+0>&1"),
                      rx(r"\bn(c|cat)\b[^\n|;]{0,80}\s-[ec]\s+/(usr/)?bin/(ba|da|z)?sh"),
                      rx(r"mkfifo\s+\S+[^\n]{0,120}/bin/(ba)?sh\s+-i[^\n]{0,120}\bn(c|cat)\b"),
                      rx(r"socat\b[^\n]{0,120}exec:[\"']?(/bin/)?(ba)?sh[^\n]{0,120}tcp")]),
    ("pipe_sh", 45, [rx(r"\b(curl|wget)\b[^\n|;&]{0,200}\|\s*(sudo\s+)?(ba|z|da)?sh\b"),
                     rx(r"\b(ba)?sh\s+(-c\s+)?[\"']?(<\(|\$\()\s*(curl|wget)\b")]),
    ("drop_run", 75, [rx(r"\b(curl|wget)\b[^\n]{0,200}(/tmp/|/dev/shm/|/var/tmp/)[\s\S]{0,200}?chmod\s+(\+x|[0-7]?7[0-7]{2})[\s\S]{0,200}?(/tmp/|/dev/shm/|/var/tmp/|\./)")]),
    ("b64_exec", 80, [rx(r"base64\s+(-d|--decode)[^\n]{0,80}\|\s*(sudo\s+)?(ba|z|da)?sh\b"),
                      rx(r"\beval\s+[\"']?\$\([^\n)]{0,300}base64\s+(-d|--decode)"),
                      rx(r"\bexec\s*\(\s*(base64\.b64decode|__import__\(['\"]base64['\"]\))")]),
    ("wipe", 95, [rx(r"\brm\s+(-[a-z]*r[a-z]*f[a-z]*|-[a-z]*f[a-z]*r[a-z]*)\s+(--no-preserve-root\s+)?/\*?(\s|;|$)"),
                  rx(r"\brm\s+[^\n]{0,40}--no-preserve-root"),
                  rx(r"\bdd\s+[^\n]{0,80}if=/dev/(zero|u?random)[^\n]{0,80}of=/dev/(sd|nvme|vd|mmcblk)"),
                  rx(r"^[^#\n]{0,80}>\s*/dev/(sd[a-z]|nvme\dn\d)\b")]),
    ("wipe_home", 75, [rx(r"\brm\s+-(rf|fr)\s+[\"']?(~|\$HOME|\$\{HOME\})[\"']?/?\*?\s*($|;|&)")]),
    ("forkbomb", 90, [rx(r"(\S{1,12})\s*\(\)\s*\{\s*\1\s*\|\s*\1\s*&\s*\}\s*;\s*\1")]),
    ("miner", 75, [rx(r"stratum\d?\+(tcp|ssl|tls)://"), rx(r"\bxmrig\b[^\n]{0,200}(-o\s|--url)"), rx(r"--donate-level[= ]\d")]),
    ("preload", 85, [rx(r"(>>?|\btee\s+(-a\s+)?|\b(cp|mv|ln)\s+[^\n]{0,80}\s)\s*/etc/ld\.so\.preload")]),
    ("persist", 75, [rx(r"(crontab\s+-|/etc/cron|/var/spool/cron)[^\n]{0,200}(curl|wget|base64|/dev/tcp)"),
                     rx(r"(curl|wget|base64|/dev/tcp)[^\n]{0,200}\|\s*crontab\b")]),
    ("sshkey", 50, [rx(r"ssh-(rsa|ed25519)\s+[A-Za-z0-9+/=]{40,}[^\n]{0,120}>>?\s*\S*authorized_keys")]),
    ("hide", 30, [rx(r"^\s*(history\s+-c\b|unset\s+HISTFILE|export\s+HISTFILE=/dev/null)"),
                  rx(r"(rm|shred)\s+[^\n]{0,40}\.bash_history")]),
    ("unguard", 40, [rx(r"\bufw\s+disable\b"), rx(r"systemctl\s+(stop|disable|mask)\s+(--now\s+)?(ufw|apparmor|firewalld)\b"),
                     rx(r"\bsetenforce\s+0\b")]),
    ("note", 70, [rx(r"(your (files|data) (have been|are) encrypted|ваши файлы (были )?зашифрованы|ваші файли зашифровано)[\s\S]{0,800}?(bitcoin|\bbtc\b|monero|\.onion)")]),
    ("webshell", 85, [rx(r"\b(eval|assert|system|passthru|shell_exec|exec)\s*\(\s*(base64_decode\s*\(\s*)?\$_(GET|POST|REQUEST|COOKIE)\b")]),
    ("powershell", 75, [rx(r"powershell[^\n]{0,120}\s-(e|enc|encodedcommand)\s+[A-Za-z0-9+/=]{40,}"),
                        rx(r"(IEX|Invoke-Expression)[^\n]{0,120}(DownloadString|Invoke-WebRequest|\biwr\b)"),
                        rx(r"vssadmin(\.exe)?\s+delete\s+shadows")]),
]

# Составные признаки: срабатывают только в сочетании (см. match_script)
SECRETS = rx(r"(\.ssh/id_(rsa|ed25519|ecdsa)\b|Login Data\b|logins\.json|key4\.db|wallet\.dat|\.gnupg/private|/etc/shadow)")
SENDS = rx(r"(\bcurl\b[^\n]{0,200}\s(-F|-T|-d|--data\S*|--upload-file|--form)\b|requests\.post\s*\(|\bwget\b[^\n]{0,120}--post-(file|data)|discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|/dev/tcp/)")
ENCRYPTS = rx(r"(openssl\s+enc\b|gpg\s+[^\n]{0,80}(-c\b|--symmetric))")
MASSLOOP = rx(r"(\bfor\b[^\n]{0,120}\bin\b|\bfind\b[^\n]{0,200}(-exec|\|\s*while))")
REMOVES = rx(r"(\brm\s+(-f\s+)?[\"']?\$|\bshred\b|-delete\b)")
KEYGRAB = rx(r"(pynput\.keyboard|xinput\s+(--)?test\b|/dev/input/event\d)")

# Типы и имена файлов
SCRIPT_EXT = {".sh", ".bash", ".zsh", ".fish", ".run", ".py", ".pyw", ".pl", ".rb", ".php", ".phtml", ".js", ".mjs",
              ".vbs", ".ps1", ".bat", ".cmd", ".hta", ".desktop", ".service", ".timer", ".lua", ".command"}
RC_NAMES = {".bashrc", ".profile", ".bash_profile", ".bash_login", ".bash_logout", ".zshrc", ".zprofile", ".xprofile",
            ".xinitrc", "rc.local", "crontab", "postinst", "preinst", "prerm", "postrm", "autorun.inf"}
MEDIA_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".mp3", ".mp4", ".mkv", ".avi", ".pdf", ".txt",
             ".doc", ".docx", ".xls", ".xlsx", ".odt", ".ods"}
DOUBLE_EXT = re.compile(r"\.(pdf|docx?|xlsx?|pptx?|odt|jpe?g|png|gif|mp[34]|avi|txt|zip)\s*\.(exe|scr|com|bat|cmd|vbs|js|ps1|sh|desktop|run|hta|jar|elf|bin)$", re.I)
EXEC_EXT = re.compile(r"\.(exe|scr|com|bat|cmd|vbs|js|ps1|hta|jar|sh|run|desktop|msi|lnk)$", re.I)
B64 = re.compile(rb"[A-Za-z0-9+/]{40,}={0,2}")
TEMP_DIRS = ("/tmp/", "/var/tmp/", "/dev/shm/")

# Профили сканирования: лимит чтения файла, глубина архивов, число и объём вложений
QUICK = dict(limit=4 << 20, depth=2, entries=500, total=48 << 20)
FULL = dict(limit=48 << 20, depth=4, entries=8000, total=512 << 20)
