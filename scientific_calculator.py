#!/usr/bin/env python3
"""
Aurora Scientific Calculator
============================
Clean, light "premium" UI built with Tkinter (standard library only).

Features
- sin, cos, tan (+ inverse via 2nd), ln, log, e^x, 10^x, sqrt, cbrt, x^2, x^y, n!, %, pi, e
- DEG / RAD mode, ANS memory, parentheses (auto-closed), live result preview
- Pop-and-vanish animation for every key press (mouse or keyboard)
- Keyboard support: digits, + - * / ^ ( ) . % Enter Backspace Esc,
  p = pi, e = Euler, s/c/t = sin/cos/tan, l = ln, g = log, r = sqrt, ! = n!, a = ANS

Security notes (built in from the start)
- NO eval()/exec(): expressions are parsed with `ast` and checked against a whitelist
- Input length, nesting depth, exponent size and factorial size are capped
- Only numbers, whitelisted constants and whitelisted functions are accepted
- All math errors are caught and shown as friendly messages (no tracebacks, no crashes)
- Standard library only: no network, no files, no subprocess

Run:  python scientific_calculator.py
"""

import ast
import math
import random
import tkinter as tk
from tkinter import font as tkfont

# ----------------------------------------------------------------------------
# Safe math engine
# ----------------------------------------------------------------------------

MAX_LEN = 300       # max characters of an expression
MAX_DEPTH = 60      # max AST nesting depth
MAX_POW = 10_000    # max absolute exponent
MAX_FACT = 170      # factorial limit (171! overflows float)


class CalcError(Exception):
    """User-facing calculation error."""


def _make_funcs(deg: bool) -> dict:
    to_rad = math.radians if deg else (lambda v: v)
    from_rad = math.degrees if deg else (lambda v: v)

    def tan(v):
        r = to_rad(v)
        if abs(math.cos(r)) < 1e-12:
            raise CalcError("Undefined")
        return math.tan(r)

    def fact(v):
        if v < 0 or v != int(v):
            raise CalcError("Invalid input")
        if v > MAX_FACT:
            raise CalcError("Too large")
        return float(math.factorial(int(v)))

    def ln(v):
        if v <= 0:
            raise CalcError("Invalid input")
        return math.log(v)

    def log10(v):
        if v <= 0:
            raise CalcError("Invalid input")
        return math.log10(v)

    return {
        "sin": lambda v: math.sin(to_rad(v)),
        "cos": lambda v: math.cos(to_rad(v)),
        "tan": tan,
        "asin": lambda v: from_rad(math.asin(v)),
        "acos": lambda v: from_rad(math.acos(v)),
        "atan": lambda v: from_rad(math.atan(v)),
        "ln": ln,
        "log": log10,
        "exp": math.exp,
        "sqrt": math.sqrt,
        "cbrt": lambda v: math.copysign(abs(v) ** (1 / 3), v),
        "fact": fact,
    }


CONSTS = {"pi": math.pi, "e": math.e}


def _div(a, b):
    if b == 0:
        raise CalcError("Can't divide by 0")
    return a / b


def _pow(a, b):
    if abs(b) > MAX_POW:
        raise CalcError("Exponent too large")
    if a == 0 and b < 0:
        raise CalcError("Can't divide by 0")
    return math.pow(a, b)


BIN_OPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: _div,
    ast.Pow: _pow,
}


def _check(v: float) -> float:
    if not math.isfinite(v):
        raise CalcError("Overflow")
    return v


def _eval(node, funcs, depth=0):
    """Evaluate a whitelisted AST node. Anything unknown is rejected."""
    if depth > MAX_DEPTH:
        raise CalcError("Too complex")
    if isinstance(node, ast.Constant):
        if type(node.value) in (int, float):          # excludes bool, str, bytes...
            return _check(float(node.value))
        raise CalcError("Invalid expression")
    if isinstance(node, ast.Name):
        if node.id in CONSTS:
            return CONSTS[node.id]
        raise CalcError("Invalid expression")
    if isinstance(node, ast.BinOp) and type(node.op) in BIN_OPS:
        left = _eval(node.left, funcs, depth + 1)
        right = _eval(node.right, funcs, depth + 1)
        return _check(BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        val = _eval(node.operand, funcs, depth + 1)
        return -val if isinstance(node.op, ast.USub) else val
    if isinstance(node, ast.Call):
        if (isinstance(node.func, ast.Name) and node.func.id in funcs
                and len(node.args) == 1 and not node.keywords):
            return _check(funcs[node.func.id](_eval(node.args[0], funcs, depth + 1)))
        raise CalcError("Invalid expression")
    raise CalcError("Invalid expression")


def evaluate(expr: str, deg: bool = True) -> float:
    """Safely evaluate a Python-syntax math expression."""
    if len(expr) > MAX_LEN:
        raise CalcError("Too long")
    try:
        tree = ast.parse(expr, mode="eval")
        return _eval(tree.body, _make_funcs(deg))
    except CalcError:
        raise
    except ZeroDivisionError:
        raise CalcError("Can't divide by 0")
    except OverflowError:
        raise CalcError("Overflow")
    except ValueError:
        raise CalcError("Invalid input")
    except (SyntaxError, RecursionError, MemoryError):
        raise CalcError("Invalid expression")


def fmt(v: float) -> str:
    """Pretty-print a result."""
    if not math.isfinite(v):
        raise CalcError("Overflow")
    if abs(v) < 1e-12:
        return "0"
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return f"{v:.12g}".replace("e+", "e")


# Display tokens -> Python syntax
FUNC_MAP = {
    "sin⁻¹(": "asin(", "cos⁻¹(": "acos(", "tan⁻¹(": "atan(",
    "eˣ(": "exp(", "10ˣ(": "10**(", "√(": "sqrt(", "∛(": "cbrt(",
}
SYMBOL_MAP = {"×": "*", "÷": "/", "^": "**", "π": "pi", "%": "*0.01", "²": "**2"}
OPS = ("+", "−", "×", "÷", "^")


def to_python(tokens) -> str:
    parts = []
    for tok in tokens:
        tok = FUNC_MAP.get(tok, tok)
        tok = SYMBOL_MAP.get(tok, tok)
        parts.append(tok.replace("−", "-"))
    s = "".join(parts)
    open_count = s.count("(") - s.count(")")
    if 0 < open_count < 50:                            # auto-close parentheses
        s += ")" * open_count
    return s


# ----------------------------------------------------------------------------
# Theme
# ----------------------------------------------------------------------------

BG = "#F3F5FB"
CARD = "#FFFFFF"
SHADOW = "#E4E8F4"
INK = "#1E2335"
MUTED = "#8D94AB"
ACCENT = "#5B6CFF"
DANGER = "#E5484D"

STYLES = {
    "num":  dict(bg="#FFFFFF", hover="#F0F2FA", press="#E2E6F4", fg=INK, outline="#E6E9F4"),
    "op":   dict(bg="#E3F6F0", hover="#D2F0E6", press="#BDE7D8", fg="#0E8F70", outline="#E3F6F0"),
    "func": dict(bg="#ECEFFF", hover="#DFE4FF", press="#CCD4FF", fg="#4655D6", outline="#ECEFFF"),
    "ctrl": dict(bg="#FFECEE", hover="#FFDFE2", press="#FFCCD1", fg=DANGER, outline="#FFECEE"),
    "eq":   dict(bg=ACCENT, hover="#4C5DF2", press="#3B4BD8", fg="#FFFFFF", outline=ACCENT),
}


def blend(c1: str, c2: str, t: float) -> str:
    """Linear blend between two hex colours (t=0 -> c1, t=1 -> c2)."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def pick_font(root) -> str:
    available = set(tkfont.families(root))
    for name in ("SF Pro Display", "Segoe UI Variable Display", "Segoe UI",
                 "Helvetica Neue", "Inter", "DejaVu Sans", "Arial"):
        if name in available:
            return name
    return "TkDefaultFont"


def safe_after(widget, ms, fn):
    """`after` that never raises if the window was closed meanwhile."""
    try:
        widget.after(ms, fn)
    except tk.TclError:
        pass


# ----------------------------------------------------------------------------
# Widgets
# ----------------------------------------------------------------------------

class RoundButton(tk.Canvas):
    RADIUS = 15

    def __init__(self, parent, spec, w, h, font, on_activate):
        super().__init__(parent, width=w, height=h, bg=BG,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.w, self.h = w, h
        self.spec = spec
        self.font = font
        self.on_activate = on_activate
        self.style = STYLES[spec["style"]]
        self._hover = False
        self._inset = 0.0

        self.rect = self.create_polygon(self._points(0), smooth=True, splinesteps=14,
                                        fill=self.style["bg"], outline=self.style["outline"], width=1)
        self.label = self.create_text(w / 2, h / 2, text=spec["text"],
                                      fill=self.style["fg"], font=font)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_down)
        self.bind("<ButtonRelease-1>", self._on_up)

    # geometry ---------------------------------------------------------------
    def _points(self, inset):
        x1 = y1 = inset + 1
        x2, y2 = self.w - inset - 1, self.h - inset - 1
        r = self.RADIUS
        return [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]

    def _paint(self, fill, inset):
        self.coords(self.rect, *self._points(inset))
        self.itemconfigure(self.rect, fill=fill)

    # public -----------------------------------------------------------------
    def set_text(self, text):
        self.itemconfigure(self.label, text=text)

    def set_style(self, name):
        self.style = STYLES[name]
        self.itemconfigure(self.label, fill=self.style["fg"])
        self.itemconfigure(self.rect, outline=self.style["outline"])
        self._paint(self.style["hover"] if self._hover else self.style["bg"], self._inset)

    def trigger(self):
        """Keyboard activation: show the press effect and fire the action."""
        self._paint(self.style["press"], 3)
        self._inset = 3
        self.on_activate(self)
        safe_after(self, 90, self._release)

    # events -----------------------------------------------------------------
    def _on_enter(self, _):
        self._hover = True
        self._paint(self.style["hover"], self._inset)

    def _on_leave(self, _):
        self._hover = False
        self._paint(self.style["bg"], self._inset)

    def _on_down(self, _):
        self._inset = 3
        self._paint(self.style["press"], 3)

    def _on_up(self, e):
        inside = 0 <= e.x <= self.w and 0 <= e.y <= self.h
        self._release()
        if inside:
            self.on_activate(self)

    def _release(self, step=0):
        """Springy release: inset eases back to 0."""
        try:
            steps = 4
            self._inset = 3 * (1 - (step + 1) / steps)
            fill = self.style["hover"] if self._hover else self.style["bg"]
            self._paint(fill, max(self._inset, 0))
            if step + 1 < steps:
                self.after(18, self._release, step + 1)
            else:
                self._inset = 0
        except tk.TclError:
            pass


class Display(tk.Canvas):
    def __init__(self, parent, w, h, family):
        super().__init__(parent, width=w, height=h, bg=BG, highlightthickness=0, bd=0)
        self.w, self.h, self.family = w, h, family

    def _fit(self, text, max_width, start, minimum, weight):
        size = start
        while size > minimum:
            if tkfont.Font(family=self.family, size=size, weight=weight).measure(text) <= max_width:
                break
            size -= 1
        return (self.family, size, weight)

    @staticmethod
    def _rounded(x1, y1, x2, y2, r):
        return [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]

    def render(self, main, secondary, badge, main_color=INK):
        self.delete("ui")
        w, h = self.w, self.h
        self.create_polygon(self._rounded(4, 8, w - 4, h - 2, 26), smooth=True,
                            fill=SHADOW, outline="", tags="ui")
        self.create_polygon(self._rounded(2, 4, w - 6, h - 8, 26), smooth=True,
                            fill=CARD, outline="#ECEFF8", tags="ui")
        self.create_text(26, 32, text=badge, anchor="w", fill=ACCENT,
                         font=(self.family, 10, "bold"), tags="ui")
        self.create_text(w - 30, 68, text=secondary, anchor="e", fill=MUTED,
                         font=self._fit(secondary, w - 70, 16, 11, "normal"), tags="ui")
        self.create_text(w - 30, 122, text=main, anchor="e", fill=main_color,
                         font=self._fit(main, w - 70, 40, 16, "bold"), tags="ui")
        self.tag_raise("pop")

    def pop(self, text):
        """Key-press animation: the pressed key grows, drifts up and fades out."""
        x = self.w / 2 + random.randint(-55, 55)
        y0 = self.h * 0.62
        item = self.create_text(x, y0, text=text, fill=ACCENT, tags="pop",
                                font=(self.family, 22, "bold"))
        steps = 20

        def tick(i=1):
            try:
                t = i / steps
                ease = 1 - (1 - t) ** 3
                size = int(22 + 26 * ease)
                self.itemconfigure(item, font=(self.family, size, "bold"),
                                   fill=blend(ACCENT, CARD, t ** 1.4))
                self.coords(item, x, y0 - 46 * ease)
                if i < steps:
                    self.after(16, tick, i + 1)
                else:
                    self.delete(item)
            except tk.TclError:
                pass

        tick()


# ----------------------------------------------------------------------------
# Application
# ----------------------------------------------------------------------------

def _b(id_, text, style, kind, token=None, alt_text=None, alt_token=None):
    return dict(id=id_, text=text, style=style, kind=kind, token=token,
                alt_text=alt_text, alt_token=alt_token)


LAYOUT = [
    [_b("second", "2nd", "func", "toggle"), _b("angle", "DEG", "func", "angle"),
     _b("(", "(", "func", "open", "("), _b(")", ")", "func", "close", ")"),
     _b("back", "⌫", "ctrl", "back")],
    [_b("sin", "sin", "func", "func", "sin(", "sin⁻¹", "sin⁻¹("),
     _b("cos", "cos", "func", "func", "cos(", "cos⁻¹", "cos⁻¹("),
     _b("tan", "tan", "func", "func", "tan(", "tan⁻¹", "tan⁻¹("),
     _b("ln", "ln", "func", "func", "ln(", "eˣ", "eˣ("),
     _b("log", "log", "func", "func", "log(", "10ˣ", "10ˣ(")],
    [_b("sqrt", "√", "func", "func", "√(", "∛", "∛("),
     _b("sq", "x²", "func", "post", "²"),
     _b("^", "xʸ", "func", "op", "^"),
     _b("π", "π", "func", "const", "π"),
     _b("e", "e", "func", "const", "e")],
    [_b("7", "7", "num", "digit", "7"), _b("8", "8", "num", "digit", "8"),
     _b("9", "9", "num", "digit", "9"), _b("÷", "÷", "op", "op", "÷"),
     _b("clear", "AC", "ctrl", "clear")],
    [_b("4", "4", "num", "digit", "4"), _b("5", "5", "num", "digit", "5"),
     _b("6", "6", "num", "digit", "6"), _b("×", "×", "op", "op", "×"),
     _b("fact", "n!", "func", "func", "fact(")],
    [_b("1", "1", "num", "digit", "1"), _b("2", "2", "num", "digit", "2"),
     _b("3", "3", "num", "digit", "3"), _b("−", "−", "op", "op", "−"),
     _b("%", "%", "func", "post", "%")],
    [_b("0", "0", "num", "digit", "0"), _b(".", ".", "num", "dot", "."),
     _b("ans", "ANS", "func", "ans"), _b("+", "+", "op", "op", "+"),
     _b("eq", "=", "eq", "eq")],
]

KEY_IDS = {**{d: d for d in "0123456789"},
           "+": "+", "-": "−", "*": "×", "x": "×", "/": "÷", "^": "^",
           "(": "(", ")": ")", ".": ".", ",": ".", "%": "%",
           "p": "π", "e": "e", "s": "sin", "c": "cos", "t": "tan",
           "l": "ln", "g": "log", "r": "sqrt", "!": "fact", "a": "ans"}


class Calculator:
    W = 350          # display / grid width
    BTN_W, BTN_H, GAP = 62, 54, 4

    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Aurora Calculator")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.family = pick_font(root)

        self.tokens: list[str] = []
        self.deg = True
        self.second = False
        self.answer: str | None = None
        self.history = ""
        self.just_evaluated = False
        self.error: str | None = None
        self.by_id: dict[str, RoundButton] = {}

        self._build()
        self.render()
        root.bind("<Key>", self.on_key)
        root.focus_set()

    # UI ---------------------------------------------------------------------
    def _build(self):
        self.display = Display(self.root, self.W, 190, self.family)
        self.display.pack(padx=15, pady=(16, 10))

        grid = tk.Frame(self.root, bg=BG)
        grid.pack(padx=15, pady=(0, 14))
        font = (self.family, 15, "bold")
        for r, row in enumerate(LAYOUT):
            for c, spec in enumerate(row):
                small = len(spec["text"]) > 3
                btn = RoundButton(grid, spec, self.BTN_W, self.BTN_H,
                                  (self.family, 12 if small else 15, "bold"),
                                  self.on_activate)
                btn.grid(row=r, column=c, padx=self.GAP, pady=self.GAP)
                self.by_id[spec["id"]] = btn
        del font
        self.by_id["eq"].set_style("eq")

    # input ------------------------------------------------------------------
    def on_key(self, e):
        ks, ch = e.keysym, e.char
        if ks in ("Return", "KP_Enter") or ch == "=":
            ident = "eq"
        elif ks == "BackSpace":
            ident = "back"
        elif ks in ("Escape", "Delete"):
            ident = "clear"
        elif ch and ch in KEY_IDS:
            ident = KEY_IDS[ch]
        else:
            return
        btn = self.by_id.get(ident)
        if btn:
            btn.trigger()

    def on_activate(self, btn: RoundButton):
        spec = btn.spec
        use_alt = self.second and spec["alt_token"]
        token = spec["alt_token"] if use_alt else spec["token"]
        popup = spec["alt_text"] if use_alt else spec["text"]
        if spec["kind"] == "angle":
            popup = "RAD" if self.deg else "DEG"
        self.display.pop(popup)
        self.handle(spec["kind"], token)

    def handle(self, kind, token):
        self.error = None
        if kind == "toggle":
            self.second = not self.second
            self._refresh_second()
        elif kind == "angle":
            self.deg = not self.deg
            self.by_id["angle"].set_text("DEG" if self.deg else "RAD")
        elif kind == "clear":
            self.tokens, self.history, self.just_evaluated = [], "", False
        elif kind == "back":
            if self.tokens:
                self.tokens.pop()
            self.just_evaluated = False
            self.history = ""
        elif kind == "eq":
            self._equals()
        else:
            self._insert(kind, token)
        self.render()

    def _refresh_second(self):
        for btn in self.by_id.values():
            if btn.spec["alt_text"]:
                btn.set_text(btn.spec["alt_text"] if self.second else btn.spec["text"])
        self.by_id["second"].set_style("eq" if self.second else "func")

    # token logic ------------------------------------------------------------
    @staticmethod
    def _is_value(tok: str) -> bool:
        return bool(tok) and (tok[-1].isdigit() or tok in (")", "π", "e", "%", "²"))

    def _insert(self, kind, token):
        if self.just_evaluated:
            if kind in ("digit", "dot", "func", "const", "open", "ans"):
                self.tokens, self.history = [], ""
            self.just_evaluated = False
        if len(self.tokens) >= MAX_LEN // 2:
            return                                       # hard input cap
        t = self.tokens
        prev = t[-1] if t else ""
        prev_val = self._is_value(prev)

        if kind == "digit":
            if prev_val and not prev[-1].isdigit():
                t.append("×")
            t.append(token)
        elif kind == "dot":
            i, has_dot = len(t) - 1, False
            while i >= 0 and (t[i].isdigit() or t[i] == "."):
                if t[i] == ".":
                    has_dot = True
                    break
                i -= 1
            if has_dot:
                return
            if prev.isdigit():
                t.append(".")
            else:
                if prev_val:
                    t.append("×")
                t += ["0", "."]
        elif kind == "op":
            while t and t[-1] in OPS and not (token == "−" and t[-1] in ("×", "÷", "^")):
                t.pop()
            if not t and token != "−":
                if self.answer is None:
                    return
                t.append(self.answer)
            elif t and t[-1].endswith("(") and token != "−":
                return
            t.append(token)
        elif kind == "open":
            if prev_val:
                t.append("×")
            t.append("(")
        elif kind == "close":
            opens = sum(x.endswith("(") for x in t) - t.count(")")
            if opens > 0 and prev_val:
                t.append(")")
        elif kind in ("func", "const"):
            if prev_val:
                t.append("×")
            t.append(token)
        elif kind == "ans":
            if self.answer is None:
                return
            if prev_val:
                t.append("×")
            t.append(self.answer)
        elif kind == "post":
            if prev_val:
                t.append(token)

    def _equals(self):
        if not self.tokens or self.just_evaluated:
            return
        try:
            text = fmt(evaluate(to_python(self.tokens), self.deg))
        except CalcError as exc:
            self.error = str(exc)
            return
        self.history = self._pretty(self.tokens) + " ="
        self.answer = text.replace("-", "−")
        self.tokens = [self.answer]
        self.just_evaluated = True

    # rendering --------------------------------------------------------------
    @staticmethod
    def _pretty(tokens) -> str:
        return "".join(f" {x} " if x in OPS else x for x in tokens).strip()

    def _preview(self) -> str:
        if self.just_evaluated or not self.tokens:
            return ""
        try:
            value = fmt(evaluate(to_python(self.tokens), self.deg)).replace("-", "−")
        except CalcError:
            return ""
        return "" if value == "".join(self.tokens) else "= " + value

    def render(self):
        badge = ("DEG" if self.deg else "RAD") + ("  ·  2ND" if self.second else "")
        pretty = self._pretty(self.tokens)
        if self.error:
            self.display.render(self.error, pretty, badge, DANGER)
        elif self.just_evaluated:
            self.display.render(pretty or "0", self.history, badge)
        else:
            self.display.render(pretty or "0", self._preview(), badge)


def main():
    root = tk.Tk()
    Calculator(root)
    root.mainloop()


if __name__ == "__main__":
    main()
