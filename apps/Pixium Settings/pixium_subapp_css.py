"""Ограничение CSS встроенных приложений их контейнерами."""
import pixium_bootstrap  # noqa: F401  (должен импортироваться первым)
import re
from pixium_eh_styles import CSS_DARK, CSS_LIGHT
from pixium_tweaks_core import core
from pixium_tweaks_styles import DARK, GRADIENT_CSS, LANG_CSS, LIGHT, PIXEL_CSS


def _scope_css_block(css_text: str, prefix: str) -> str:
    """Scope CSS rules under `prefix` so sub-apps keep their look without affecting the outer shell."""
    cleaned = re.sub(r"/\*.*?\*/", "", css_text, flags=re.S)
    out = []
    i = 0
    n = len(cleaned)
    while i < n:
        while i < n and cleaned[i].isspace():
            i += 1
        if i >= n:
            break
        if cleaned[i] == "@":
            brace = cleaned.find("{", i)
            semi = cleaned.find(";", i)
            if semi != -1 and (brace == -1 or semi < brace):
                out.append(cleaned[i:semi + 1])
                i = semi + 1
                continue
            if brace != -1:
                depth = 1
                j = brace + 1
                while j < n and depth > 0:
                    if cleaned[j] == "{":
                        depth += 1
                    elif cleaned[j] == "}":
                        depth -= 1
                    j += 1
                out.append(cleaned[i:j])
                i = j
                continue
        brace = cleaned.find("{", i)
        if brace == -1:
            break
        sel_str = cleaned[i:brace].strip()
        depth = 1
        j = brace + 1
        while j < n and depth > 0:
            if cleaned[j] == "{":
                depth += 1
            elif cleaned[j] == "}":
                depth -= 1
            j += 1
        body = cleaned[brace:j]
        scoped_sels = []
        for sel in sel_str.split(","):
            s = sel.strip()
            if not s:
                continue
            if s.startswith(("window.background", "window.csd", "window.dialog", "window.messagedialog", "window", "dialog")):
                # Map top-level window rules onto the sub-app container itself
                rest = re.sub(r"^(?:window(?:\.[a-zA-Z0-9_-]+)?(?:\s*>\s*decoration)?|dialog(?:\.[a-zA-Z0-9_-]+)?)\s*", "", s)
                scoped_sels.append(f"{prefix} {rest}".strip() if rest else prefix)
            elif s.startswith(".opaque-bg"):
                scoped_sels.append(f"{prefix}{s}")
                scoped_sels.append(f"{prefix} {s}")
            else:
                scoped_sels.append(f"{prefix} {s}")
        if scoped_sels:
            out.append(", ".join(scoped_sels) + " " + body)
        i = j
    return "\n".join(out)


# CSS обоих встроенных приложений под текущую тему.
def _build_subapp_css(dark: bool) -> str:
    eh_css = _scope_css_block(CSS_DARK if dark else CSS_LIGHT, ".easyhelper-view")
    pt_css = ""
    if core is not None:
        pal = DARK if dark else LIGHT
        raw_pt = re.sub(
            r"@(\w+)",
            lambda m: pal.get(m.group(1)) or DARK[m.group(1)],
            getattr(core, "CSS_TEMPLATE", "") + LANG_CSS + PIXEL_CSS + GRADIENT_CSS,
        )
        pt_css = _scope_css_block(raw_pt, ".tweaks-view")
    return eh_css + "\n" + pt_css
