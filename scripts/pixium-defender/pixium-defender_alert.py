"""Окно предупреждения об угрозе: оформление (CSS), кнопки действий, подтверждение и выбор языка."""
import ctypes

from pixium_defender_utils import clean
from pixium_defender_i18n import LANGUAGES, LANG_INDEX, RTL_LANGS, tx, current_lang, set_lang, save_lang
from pixium_defender_graphics import LEVEL_COLOR, logo_canvas, icon_canvas, stripe_canvas, meter_canvas
from pixium_defender_gtk import Gtk
from pixium_defender_actions import act

# @LV@ заменяется цветом уровня угрозы
CSS = """
* { font-family: 'Pixelify Sans', 'Silkscreen', 'Unifont', 'DejaVu Sans Mono', monospace; }
window { background-color:#181326; color:#e8e3f3; }
label { color:#e8e3f3; font-size:14px; }
.level { font-size:22px; font-weight:bold; color:@LV@; }
.dim { color:#8f88a6; font-size:12px; }
.card { background-color:#2a2142; border:2px solid #4a3d6e; border-left:6px solid @LV@; box-shadow:4px 4px 0 #0d0916; padding:10px 12px; }
.name { color:#d8b4fe; font-weight:bold; }
.cmdbox { background-color:#1e182f; border:2px solid #4a3d6e; border-bottom-width:4px; padding:8px 10px; }
.cmd { font-family:'Unifont','DejaVu Sans Mono',monospace; font-size:13px; color:#e9d5ff; }
button { background-image:none; background-color:#181326; color:#e8e3f3; border:2px solid #4a3d6e; border-radius:0;
         box-shadow:3px 3px 0 #0d0916; padding:7px 12px; text-shadow:none; -gtk-icon-shadow:none; }
button label { color:inherit; }
button:hover { background-color:#34285a; }
button:active { box-shadow:none; }
button:focus { border-color:#d8b4fe; }
button.danger { background-color:#dc2626; border-color:#7f1d1d; }
button.danger:hover { background-color:#ef4444; }
button.danger label { color:#ffffff; }
button.accent { background-color:#a855f7; border-color:#6b21a8; }
button.accent:hover { background-color:#b66cfa; }
button.accent label { color:#ffffff; }
button.danger:focus, button.accent:focus { border-color:#ffffff; }
popover, popover.background { background-color:#3c3c3c; color:#ececec; border:1px solid #6e6e6e; }
popover label { color:#ececec; font-size:14px; }
popover .dim { color:#a8a8a8; font-size:12px; }
popover list, popover row, popover scrolledwindow, popover viewport { background-color:transparent; border-radius:0; }
popover row:hover { background-color:#555555; }
popover entry { background-color:#2b2b2b; color:#ececec; border:2px solid #6e6e6e; border-radius:0; box-shadow:none; }
popover entry:focus { border-color:#bdbdbd; }
"""


def show_alert(f, index=1, total=1):
    """Окно предупреждения. Код: 0 — закрыто, 10 — «остальные не показывать», 3 — нет графики.
    Состояния окна: ask (выбор действия) → confirm (подтверждение удаления/остановки) → done (результат)."""
    try:
        ui = Gtk()
    except (OSError, RuntimeError, AttributeError):
        return 3
    g, level = ui.g, f["level"]
    g.gtk_widget_set_default_direction(2 if current_lang().split("_")[0] in RTL_LANGS else 1)
    state = {"mode": "ask", "result": None, "phase": 0, "rc": 0, "confirm": None}

    provider = g.gtk_css_provider_new()
    css = CSS.replace("@LV@", LEVEL_COLOR[level]).encode()
    g.gtk_css_provider_load_from_data(provider, css, len(css), None)
    g.gtk_style_context_add_provider_for_screen(ui.gdk.gdk_screen_get_default(), provider, 800)

    # ── каркас окна ──
    win = g.gtk_window_new(0)
    g.gtk_window_set_resizable(win, 0)
    g.gtk_window_set_keep_above(win, 1)
    g.gtk_window_set_position(win, 1)
    g.gtk_window_set_urgency_hint(win, 1)
    g.gtk_container_set_border_width(win, 20)
    root = ui.box(spacing=12)
    g.gtk_widget_set_size_request(root, 480, -1)
    g.gtk_container_add(win, root)

    top = ui.box(False, 8)
    counter = ui.label("%d / %d" % (index, total) if total > 1 else "", "dim")
    lang_btn = g.gtk_menu_button_new()
    ui.pack(top, counter)
    g.gtk_box_pack_end(top, lang_btn, 0, 0, 0)

    stripe = ui.image(stripe_canvas(level, 0))
    icon = ui.image(icon_canvas(level))
    title = ui.image(logo_canvas("PIXIUM DEFENDER", 4))
    head = ui.label(cls="level", center=True)
    meter = ui.image(meter_canvas(level))

    # ── причины и совет ──
    card = ui.box(spacing=6)
    ui.css_class(card, "card")
    why = ui.label(cls="name")
    advice = ui.label()
    ui.pack(card, why, advice)

    # ── путь к объекту ──
    pathbox = ui.box(spacing=4)
    ui.css_class(pathbox, "cmdbox")
    obj = ui.label(cls="dim")
    shown = f["path"] if len(f["path"]) < 300 else "…" + f["path"][-297:]
    if f["kind"] == "process":
        shown += "   [PID %d]" % f["pid"]
    ui.pack(pathbox, obj, ui.label(shown, "cmd", select=True))

    # ── кнопки ──
    status = ui.label(cls="dim", center=True)
    row1, row2 = ui.box(False, 10), ui.box(False, 10)
    for r in (row1, row2):
        g.gtk_box_set_homogeneous(r, 1)
    primary = ui.button("danger")
    quar = ui.button("accent")
    allow = ui.button()
    later = ui.button()
    skip = ui.button()
    yes = ui.button("danger")
    no = ui.button()
    close = ui.button("accent")
    is_proc = f["kind"] == "process"
    system_file = f["path"] == "/etc/ld.so.preload"
    ask_widgets = [row2]
    if not system_file:
        ui.pack(row1, primary, expand=True)
        ask_widgets.append(row1)
        if not is_proc:
            ui.pack(row1, quar, expand=True)
    ui.pack(row2, allow, later, expand=True)
    row3 = ui.box(False, 10)
    g.gtk_box_set_homogeneous(row3, 1)
    ui.pack(row3, no, yes, expand=True)

    ui.pack(root, top, stripe, icon, title, head, meter, card, pathbox, status, row1, row2, row3, skip, close)

    # ── выбор языка: всплывающее окно с поиском и списком (как в EasyHelper), серое ──
    pop = g.gtk_popover_new(None)
    pbox = ui.box(spacing=6)
    for side in ("top", "bottom", "start", "end"):
        getattr(g, "gtk_widget_set_margin_" + side)(pbox, 8)
    search = g.gtk_search_entry_new()
    lbox = g.gtk_list_box_new()
    g.gtk_list_box_set_selection_mode(lbox, 0)
    g.gtk_list_box_set_activate_on_single_click(lbox, 1)
    checks = []
    for code, native, eng, _g in LANGUAGES:
        h = ui.box(False, 10)
        for side in ("top", "bottom"):
            getattr(g, "gtk_widget_set_margin_" + side)(h, 4)
        for side in ("start", "end"):
            getattr(g, "gtk_widget_set_margin_" + side)(h, 6)
        n = g.gtk_label_new(native.encode())
        g.gtk_label_set_xalign(n, 0)
        g.gtk_widget_set_hexpand(n, 1)
        g.gtk_box_pack_start(h, n, 1, 1, 0)
        if eng != native:
            e = g.gtk_label_new(eng.encode())
            ui.css_class(e, "dim")
            g.gtk_box_pack_start(h, e, 0, 0, 0)
        ck = g.gtk_label_new(b"")
        g.gtk_box_pack_start(h, ck, 0, 0, 0)
        checks.append(ck)
        g.gtk_container_add(lbox, h)

    def lang_filter(row, _data):
        """Фильтр списка языков по строке поиска (код, родное и английское название)."""
        q = (g.gtk_entry_get_text(search) or b"").decode("utf-8", "replace").strip().lower()
        if not q:
            return 1
        code, native, eng, _g = LANGUAGES[g.gtk_list_box_row_get_index(row)]
        return 1 if q in (native + " " + eng + " " + code).lower() else 0

    filter_cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lang_filter)
    ui.keep.append(filter_cb)
    g.gtk_list_box_set_filter_func(lbox, ctypes.cast(filter_cb, ctypes.c_void_p), None, None)
    ui.signal(search, "search-changed", lambda: g.gtk_list_box_invalidate_filter(lbox))

    sw = g.gtk_scrolled_window_new(None, None)
    g.gtk_scrolled_window_set_policy(sw, 2, 1)
    g.gtk_scrolled_window_set_min_content_height(sw, 360)
    g.gtk_scrolled_window_set_min_content_width(sw, 320)
    g.gtk_container_add(sw, lbox)
    ui.pack(pbox, search)
    ui.pack(pbox, sw, expand=True)
    g.gtk_container_add(pop, pbox)
    g.gtk_widget_show_all(pbox)
    g.gtk_menu_button_set_popover(lang_btn, pop)

    def render():
        """Перерисовывает все тексты на текущем языке и показывает виджеты нужного состояния."""
        cur = current_lang()
        g.gtk_window_set_title(win, ("Pixium Defender — " + tx("win")).encode())
        g.gtk_button_set_label(lang_btn, ("🌐 " + LANG_INDEX[cur][1]).encode())
        g.gtk_widget_set_tooltip_text(lang_btn, tx("lang_tip").encode())
        g.gtk_entry_set_placeholder_text(search, tx("lang_search").encode())
        for (code, _n, _e, _g2), ck in zip(LANGUAGES, checks):
            ui.set_text(ck, "✓" if code == cur else "  ")
        ui.set_text(head, tx("lv%d" % level))
        lines = []
        for key, inner in f["reasons"]:
            lines.append("▪ " + tx(key) + (" (%s: %s)" % (tx("inside"), clean(inner)[-120:]) if inner else ""))
        ui.set_text(why, "\n".join(lines))
        ui.set_text(advice, "→ " + tx("adv%d" % level))
        ui.set_text(obj, tx("object") + ":")
        for w, k in ((primary, "kill" if is_proc else "delete"), (quar, "quar"), (allow, "allow"), (later, "later"),
                     (skip, "stop_all"), (no, "cancel"), (close, "close"),
                     (yes, "yes_kill" if is_proc else "yes_del")):
            g.gtk_button_set_label(w, tx(k).encode())
        mode = state["mode"]
        if mode == "ask":
            msg = tx("untouched")
        elif mode == "confirm":
            msg = "⚠ " + tx("ask_kill" if is_proc else "ask_del")
        else:
            ok, key, extra = state["result"]
            msg = tx(key) + ((" " + extra) if extra else "")
        ui.set_text(status, msg)
        for w in ask_widgets:
            (g.gtk_widget_show if mode == "ask" else g.gtk_widget_hide)(w)
        (g.gtk_widget_show if mode == "ask" and total > index else g.gtk_widget_hide)(skip)
        (g.gtk_widget_show if mode == "confirm" else g.gtk_widget_hide)(row3)
        (g.gtk_widget_show if mode == "done" else g.gtk_widget_hide)(close)
        g.gtk_window_resize(win, 520, 100)
        g.gtk_widget_grab_focus({"ask": later, "confirm": no, "done": close}[mode])

    def to(mode):
        state["mode"] = mode
        render()

    def run(what):
        state["result"] = act(f, what)
        to("done")

    def pick_lang(i):
        """Выбор языка из списка: применяется сразу и записывается в общий файл настроек (его читает и EasyHelper)."""
        code = LANGUAGES[i][0]
        g.gtk_popover_popdown(pop)

        def apply():
            if code == current_lang():
                return
            set_lang(code)
            try:
                save_lang(code)
            except OSError:
                pass
            g.gtk_widget_set_default_direction(2 if current_lang().split("_")[0] in RTL_LANGS else 1)
            render()
        ui.idle(apply)

    def finish(rc=0):
        state["rc"] = rc
        g.gtk_main_quit()

    ui.row_activated(lbox, pick_lang)
    ui.clicked(primary, lambda: to("confirm"))
    ui.clicked(yes, lambda: run("kill" if is_proc else "delete"))
    ui.clicked(no, lambda: to("ask"))
    ui.clicked(quar, lambda: run("quarantine"))
    ui.clicked(allow, lambda: run("allow"))
    ui.clicked(later, finish)
    ui.clicked(close, finish)
    ui.clicked(skip, lambda: finish(10))
    ui.connect(win, "delete-event", finish)

    if level >= 3:  # тревожные уровни: бегущая полоса (кадры готовятся заранее)
        frames = [ui.pixbuf(stripe_canvas(level, p)) for p in range(6)]

        def blink():
            state["phase"] = (state["phase"] + 1) % 6
            g.gtk_image_set_from_pixbuf(stripe, frames[state["phase"]])
        ui.every(180 if level == 4 else 350, blink)

    g.gtk_widget_show_all(win)
    render()
    g.gtk_window_present(win)
    g.gtk_main()
    return state["rc"]
