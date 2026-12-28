"""Общие константы: имена GSettings-схем и D-Bus-сервисов."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)


# ── panels: each returns [(group title, [rows])] ─────────────────────
D = "org.gnome.desktop."

PW = "org.gnome.settings-daemon.plugins.power"

# ── D-Bus services, the same ones GNOME Settings talks to ────────────
NM, NMP = "org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager"

BZ, CD, PK = "org.bluez", "org.freedesktop.ColorManager", "org.opensuse.CupsPkHelper.Mechanism"

# ── system services and files instead of command-line tools ──────────
ACC, AP = "org.freedesktop.Accounts", "/org/freedesktop/Accounts"

SD, SDP = "org.freedesktop.systemd1", "/org/freedesktop/systemd1"

PP = "org.freedesktop.UPower.PowerProfiles"

TD = ("org.freedesktop.timedate1", "/org/freedesktop/timedate1", "org.freedesktop.timedate1")
