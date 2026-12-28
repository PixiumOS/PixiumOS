"""EasyHelper: встроенные скрипты и Dockerfile песочницы."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)


# ════════════════════════════════════════════════════════════════════
#  ПЕСОЧНИЦА: файлы, движок, запуск
# ════════════════════════════════════════════════════════════════════
ZSHRC = r'''# EasyHelper sandbox zsh
export LANG=C.UTF-8
export TERM=${TERM:-xterm-256color}
HISTFILE=~/.zsh_history
HISTSIZE=50000
SAVEHIST=50000
if [ -r /opt/easyhelper/seed_history ] && [ ! -s "$HISTFILE" ]; then
  cp /opt/easyhelper/seed_history "$HISTFILE" 2>/dev/null
fi
setopt APPEND_HISTORY SHARE_HISTORY INC_APPEND_HISTORY HIST_IGNORE_DUPS HIST_REDUCE_BLANKS
setopt AUTO_CD INTERACTIVE_COMMENTS PROMPT_SUBST
autoload -Uz compinit && compinit -u -d ~/.zcompdump
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Z}'
zstyle ':completion:*' list-colors ''
autoload -Uz colors && colors
bindkey -e
bindkey '^[[A' history-beginning-search-backward
bindkey '^[OA' history-beginning-search-backward
bindkey '^[[B' history-beginning-search-forward
bindkey '^[OB' history-beginning-search-forward
bindkey '^[[3~' delete-char
bindkey '^[[H' beginning-of-line
bindkey '^[[F' end-of-line
PROMPT='%F{141}sandbox%f%F{245}@%f%F{51}easyhelper%f %F{221}%~%f %F{141}❯%f '
alias ls='ls --color=auto' ll='ls -alF --color=auto' la='ls -A --color=auto' grep='grep --color=auto'
precmd() { print -Pn "\e]0;sandbox:%~\a" }
ZSH_AUTOSUGGEST_STRATEGY=(history completion)
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=244'
for f in /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh \
         /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh; do
  [ -r "$f" ] && source "$f" && break
done
# подсветка синтаксиса — строго последней
for f in /usr/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh \
         /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh; do
  [ -r "$f" ] && source "$f" && break
done
print -P "%F{141}${EH_MSG1A:-EasyHelper sandbox}%f${EH_MSG1B}"
print -P "%F{245}${EH_MSG2}%f\n"
'''

DOCKERFILE = '''FROM docker.io/library/ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \\
    zsh zsh-autosuggestions zsh-syntax-highlighting sudo ca-certificates locales \\
    nano vim-tiny curl wget git htop tree less man-db manpages procps psmisc \\
    iputils-ping iproute2 net-tools dnsutils file zip unzip lsb-release \\
    bash-completion pciutils usbutils bsdmainutils unminimize \\
    && (yes | unminimize || true)
RUN useradd -m -s /usr/bin/zsh -G sudo user \\
    && echo 'user ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/user && chmod 0440 /etc/sudoers.d/user
COPY --chown=user:user zshrc /home/user/.zshrc
COPY seed_history /opt/easyhelper/seed_history
USER user
WORKDIR /home/user
CMD ["zsh"]
'''

# аргументы: $1 движок, $2 образ, $3 папка, $4 имя, $5/$6/$7 — сообщения
BOOT_SCRIPT = r'''
engine="$1"; img="$2"; dir="$3"; name="$4"
"$engine" rm -f "$name" >/dev/null 2>&1
if ! "$engine" image inspect "$img" >/dev/null 2>&1; then
  echo "$5"
  "$engine" build -t "$img" "$dir" || { echo "$6"; read -rsn1 -p "$7"; exit 1; }
fi
exec "$engine" run --rm -it --name "$name" --hostname easyhelper --memory 1g --pids-limit 512 --security-opt no-new-privileges=false \
  -e TERM=xterm-256color -e COLORTERM=truecolor -e EH_MSG1A -e EH_MSG1B -e EH_MSG2 "$img"
'''

# ── обёртки для режима bubblewrap (там sudo не работает: ядро запрещает повышение привилегий)
SHIM_SUDO = r'''#!/bin/bash
# EasyHelper sandbox: эмуляция sudo (повышать права не нужно и нельзя)
while [ $# -gt 0 ]; do
  case "$1" in
    -u|-g|-h|-p|-C|-D|-R|-T|-U) shift 2 ;;
    --) shift; break ;;
    -*) shift ;;
    *) break ;;
  esac
done
if [ $# -eq 0 ]; then
  exec "${SHELL:-/bin/bash}"
fi
exec "$@"
'''

SHIM_APT = r'''#!/bin/bash
# EasyHelper sandbox: безопасная имитация apt (настоящая система не меняется)
me="${0##*/}"
sub=""
pk=()
for a in "$@"; do
  case "$a" in
    -*) ;;
    *) if [ -z "$sub" ]; then sub="$a"; else pk+=("$a"); fi ;;
  esac
done
note() { printf '\033[2m%s\033[0m\n' "${EH_MSG3:-[sandbox] simulated}"; }
lists() {
  echo "Reading package lists... Done"
  echo "Building dependency tree... Done"
  echo "Reading state information... Done"
}
case "$sub" in
  update)
    sleep 0.4
    echo "Hit:1 http://archive.ubuntu.com/ubuntu noble InRelease"
    echo "Hit:2 http://archive.ubuntu.com/ubuntu noble-updates InRelease"
    echo "Hit:3 http://archive.ubuntu.com/ubuntu noble-backports InRelease"
    echo "Hit:4 http://security.ubuntu.com/ubuntu noble-security InRelease"
    lists
    echo "All packages are up to date."
    note ;;
  upgrade|full-upgrade|dist-upgrade)
    sleep 0.3
    lists
    echo "Calculating upgrade... Done"
    echo "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded."
    note ;;
  autoremove|autopurge)
    lists
    echo "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded."
    note ;;
  autoclean|auto-clean)
    lists
    note ;;
  clean)
    note ;;
  install|reinstall)
    lists
    if [ ${#pk[@]} -gt 0 ]; then
      echo "The following NEW packages will be installed:"
      echo "  ${pk[*]}"
    fi
    echo "0 upgraded, ${#pk[@]} newly installed, 0 to remove and 0 not upgraded."
    for p in "${pk[@]}"; do echo "Setting up $p ..."; done
    note ;;
  remove|purge)
    lists
    if [ ${#pk[@]} -gt 0 ]; then
      echo "The following packages will be REMOVED:"
      echo "  ${pk[*]}"
    fi
    echo "0 upgraded, 0 newly installed, ${#pk[@]} to remove and 0 not upgraded."
    for p in "${pk[@]}"; do echo "Removing $p ..."; done
    note ;;
  *)
    exec "/usr/bin/$me" "$@" ;;
esac
'''
