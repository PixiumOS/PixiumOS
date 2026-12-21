"""Безопасный разбор выражения zram-size (без eval)."""
import math
import re


def _zram_fn1(f):
    def g(args):
        if len(args) != 1:
            raise ValueError("функция принимает один аргумент")
        return f(args[0])
    return g
 
 
_ZRAM_FUNCS = {
    "min": min, "max": max,
    "ceil": _zram_fn1(math.ceil), "int": _zram_fn1(math.trunc),
    "round": _zram_fn1(round), "abs": _zram_fn1(abs),
}
_ZRAM_TOK = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([A-Za-z_][A-Za-z_0-9]*)|(.))")
 
 
def eval_zram_size(expr: str, ram_mib: float) -> float:
    """Разбирает zram-size по грамматике zram-generator (ram, + - * / % ^, min/max/ceil/int/round/abs).
    Бросает ValueError с понятным текстом, если выражение некорректно. Результат — MiB."""
    s = expr.strip()
    if not s:
        raise ValueError("пусто")
    toks, pos = [], 0
    while pos < len(s):
        m = _ZRAM_TOK.match(s, pos)
        if not m:
            break
        num, ident, sym = m.groups()
        pos = m.end()
        if num is not None:
            toks.append(("num", float(num)))
        elif ident is not None:
            toks.append(("id", ident))
        elif sym is not None and sym in "+-*/%^(),":
            toks.append(("op", sym))
        else:
            raise ValueError(f"недопустимый символ «{sym}»")
    idx = 0
 
    def peek():
        return toks[idx] if idx < len(toks) else (None, None)
 
    def take():
        nonlocal idx
        t = toks[idx]
        idx += 1
        return t
 
    def expect(sym):
        if peek() != ("op", sym):
            raise ValueError(f"ожидалось «{sym}»")
        take()
 
    def expr_():
        v = term()
        while peek() in (("op", "+"), ("op", "-")):
            o = take()[1]
            r = term()
            v = v + r if o == "+" else v - r
        return v
 
    def term():
        v = unary()
        while peek() in (("op", "*"), ("op", "/"), ("op", "%")):
            o = take()[1]
            r = unary()
            if o == "*":
                v = v * r
            else:
                if r == 0:
                    raise ValueError("деление на ноль")
                v = v / r if o == "/" else math.fmod(v, r)
        return v
 
    def unary():
        if peek() == ("op", "-"):
            take()
            return -unary()
        return power()
 
    def power():
        base = atom()
        if peek() == ("op", "^"):
            take()
            return base ** unary()
        return base
 
    def atom():
        kind, val = peek()
        if kind is None:
            raise ValueError("выражение оборвано")
        take()
        if kind == "num":
            return val
        if kind == "op" and val == "(":
            v = expr_()
            expect(")")
            return v
        if kind == "id":
            if val == "ram":
                return float(ram_mib)
            if val == "e":
                return math.e
            if val == "pi":
                return math.pi
            if val in _ZRAM_FUNCS:
                expect("(")
                args = [expr_()]
                while peek() == ("op", ","):
                    take()
                    args.append(expr_())
                expect(")")
                return float(_ZRAM_FUNCS[val](args))
            raise ValueError(f"неизвестное имя «{val}»")
        raise ValueError(f"неожиданный символ «{val}»")
 
    result = expr_()
    if idx != len(toks):
        raise ValueError("лишние символы после выражения")
    return result
