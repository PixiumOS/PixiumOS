#~ pixium_defender_graphics.py: пиксельный шрифт, значки, полосы
# ══════════════════════════ ОКНА (системный GTK3 напрямую, ctypes) ══════════════════════════
FONT5 = {  # собственный пиксельный шрифт 5×7 для логотипа
    "P": "11110 10001 10001 11110 10000 10000 10000", "I": "11111 00100 00100 00100 00100 00100 11111",
    "X": "10001 10001 01010 00100 01010 10001 10001", "U": "10001 10001 10001 10001 10001 10001 01110",
    "M": "10001 11011 10101 10101 10001 10001 10001", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "N": "10001 11001 11001 10101 10011 10011 10001", "R": "11110 10001 10001 11110 10100 10010 10001",
    " ": "000 000 000 000 000 000 000",
}
ICONS = {  # # — цвет уровня, o — тёмный, + — блик
    4: ["....########....", "..############..", ".##++##########.", ".#++###########.", "################",
        "##oooo####oooo##", "##oooo####oooo##", "##oooo####oooo##", "######o##o######", ".#####oooo#####.",
        "..############..", "...##########...", "...##o##o##o#...", "...##o##o##o#...", "....########....", "................"],
    3: [".......##.......", "......####......", "......####......", ".....##++##.....", ".....#+oo##.....",
        "....##+oo###....", "....###oo###....", "...####oo####...", "...####oo####...", "..#####oo#####..",
        "..############..", ".######oo######.", ".######oo######.", "################", "################", "................"],
    2: [".......##.......", "......####......", ".....##++##.....", "....##++####....", "...##++oo####...",
        "..##+##oo#####..", ".#######oo#####.", "########oo######", "########oo######", ".##############.",
        "..#####oo#####..", "...####oo####...", "....########....", ".....######.....", "......####......", ".......##......."],
    1: ["....########....", "...##++######...", "..##++########..", "..###oooooo###..", "..##oo####oo##..",
        "..########oo##..", "..########oo##..", "..######ooo###..", "..#####oo#####..", "..#####oo#####..",
        "..############..", "..#####oo#####..", "..#####oo#####..", "...##########...", "....########....", "................"],
}
LEVEL_COLOR = {4: "#ef4444", 3: "#f97316", 2: "#facc15", 1: "#a855f7"}
GRADIENT = [(0xf9, 0x73, 0x16), (0xe4, 0x6b, 0x50), (0xd0, 0x64, 0x86), (0xba, 0x5c, 0xc0), (0xa8, 0x55, 0xf7)]


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 4)

    def rect(self, x, y, w, h, c):
        line = bytes(c) + b"\xff"
        for yy in range(max(0, y), min(self.h, y + h)):
            a, b = max(0, x), min(self.w, x + w)
            if b > a:
                self.px[(yy * self.w + a) * 4:(yy * self.w + b) * 4] = line * (b - a)


def logo_canvas(text, s):
    glyphs = [FONT5[ch].split() for ch in text]
    cols = sum(len(g[0]) + 1 for g in glyphs) - 1
    c = Canvas(cols * s + s, 7 * s + s)
    cells, x = [], 0
    for g in glyphs:
        cells += [(x + i, j) for j, row in enumerate(g) for i, v in enumerate(row) if v == "1"]
        x += len(g[0]) + 1
    for i, j in cells:  # жёсткая пиксельная тень, как в EasyHelper
        c.rect(i * s + s // 2 + 1, j * s + s // 2 + 1, s, s, (0x0d, 0x09, 0x16))
    for i, j in cells:  # градиент оранжевый → фиолетовый, как в EasyHelper
        t = i / max(1, cols - 1) * (len(GRADIENT) - 1)
        k = min(int(t), len(GRADIENT) - 2)
        col = tuple(round(a + (b - a) * (t - k)) for a, b in zip(GRADIENT[k], GRADIENT[k + 1]))
        c.rect(i * s, j * s, s, s, col)
    return c


def grad(t):
    """Цвет градиента оранжевый -> фиолетовый, t от 0 до 1."""
    t = max(0.0, min(1.0, t)) * (len(GRADIENT) - 1)
    k = min(int(t), len(GRADIENT) - 2)
    return tuple(round(a + (b - a) * (t - k)) for a, b in zip(GRADIENT[k], GRADIENT[k + 1]))


def icon_canvas(level, s=6):
    c = Canvas(16 * s, 16 * s)
    for j, row in enumerate(ICONS[level]):
        for i, ch in enumerate(row):
            base = grad((i + j) / 30)
            cmap = {"#": base, "o": (0x18, 0x13, 0x26), "+": tuple(min(255, v + 90) for v in base)}
            if ch in cmap:
                c.rect(i * s, j * s, s, s, cmap[ch])
    return c


def stripe_canvas(level, phase, w=480, h=12):
    c = Canvas(w, h)
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            on = ((x + y) // 4 + phase) % 6 < 3
            c.rect(x, y, 4, 4, grad(x / (w - 4)) if on else (0x2a, 0x21, 0x42))
    return c


def meter_canvas(level, w=240, h=14):
    c = Canvas(w, h)
    for i in range(4):
        x0 = i * (w // 4)
        for x in range(x0, x0 + w // 4 - 6):
            c.rect(x, 0, 1, h, grad(x / (w - 7)) if i < level else (0x3a, 0x30, 0x58))
    return c


