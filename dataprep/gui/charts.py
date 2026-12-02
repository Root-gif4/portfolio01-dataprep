"""数字の枠と棒グラフ（追加のライブラリを使わず tk.Canvas で描く）。

どれも大きさが変わるたびに描き直す。
"""

from __future__ import annotations

import math
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable, Sequence

from . import theme

Number = float | int


def fmt_number(v: Number) -> str:
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.1f}"
    return f"{int(v):,}"


def nice_ticks(vmax: float, count: int = 5) -> list[float]:
    """0 から vmax までの、きりのよい目盛り。"""
    if vmax <= 0:
        return [0, 1]
    raw = vmax / count
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    n = math.ceil(vmax / step - 1e-9)
    return [step * i for i in range(n + 1)]


def _fit(text: str, font: tkfont.Font, width: int) -> str:
    """幅に入らない文字は「…」で切る。"""
    if font.measure(text) <= width:
        return text
    while text and font.measure(text + "…") > width:
        text = text[:-1]
    return text + "…"


class _CanvasBox(tk.Canvas):
    def __init__(self, master, height: int, **kw):
        super().__init__(master, height=height, background=theme.BG, highlightthickness=0, borderwidth=0, **kw)
        self.bind("<Configure>", lambda e: self.redraw())
        self.after_idle(self.redraw)
        theme.on_change(self._recolor)

    def _recolor(self) -> None:
        self.configure(background=theme.BG)
        self.redraw()

    def redraw(self) -> None:  # 子クラスで描く
        raise NotImplementedError


def _round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float, **kw) -> None:
    """角の丸い四角（canvas には無いので、なめらかな多角形で描く）。"""
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    canvas.create_polygon(pts, smooth=True, **kw)


class StatCard(_CanvasBox):
    """数字の枠。小さな見出し・大きな数字・補足、または項目（2列）を出す。

    色は使わず、文字の大きさと濃さで読む順を決める。tone="danger" のときだけ数字を赤にする。
    """

    def __init__(self, master, height: int = 120, radius: int = 10, **kw):
        super().__init__(master, height=height, **kw)
        self.radius = radius
        self.caption = ""
        self.title = ""
        self.subtitle = ""
        self.tone: str | None = None
        self.metrics: list[tuple[str, str, bool]] = []
        self.f_caption = tkfont.Font(family=theme.FAMILY, size=9)
        self.f_title = tkfont.Font(family=theme.NUM_FAMILY, size=20, weight="bold")
        self.f_title_text = tkfont.Font(family=theme.FAMILY, size=14, weight="bold")
        self.f_label = tkfont.Font(family=theme.FAMILY, size=8)
        self.f_value = tkfont.Font(family=theme.NUM_FAMILY, size=12, weight="bold")
        self.f_sub = tkfont.Font(family=theme.FAMILY, size=9)

    def set(self, caption: str = "", title: str = "", subtitle: str = "",
            metrics: Sequence[tuple[str, str, bool]] = (), tone: str | None = None) -> None:
        """metrics は (見出し, 値, 強調するか) の並び。2列で並べる。"""
        self.caption, self.title, self.subtitle, self.tone = caption, title, subtitle, tone
        self.metrics = list(metrics)
        self.redraw()

    def _title_font(self) -> tkfont.Font:
        # 数字なら欧文の書体、商品名などの文字なら日本語の書体
        plain = self.title.replace(",", "").replace(".", "").replace("%", "").replace("—", "")
        return self.f_title if plain.isdigit() or self.title == "—" else self.f_title_text

    def _needed_height(self) -> int:
        """中身が入る高さ（フォントの大きさから計算する。画面の拡大率が違っても重ならないように）。"""
        ls = lambda f: f.metrics("linespace")  # noqa: E731
        h = 16
        if self.caption:
            h += ls(self.f_caption) + 4
        if self.title:
            h += ls(self._title_font()) + 4
        if self.subtitle:
            h += ls(self.f_sub)
        rows = (len(self.metrics) + 1) // 2
        if rows:
            h += 12 + rows * (ls(self.f_label) + ls(self.f_value) + 4) + (rows - 1) * 12
        return h + 16

    def redraw(self) -> None:
        needed = self._needed_height()
        if int(self.cget("height")) != needed:
            self.configure(height=needed)  # 大きさが変わると <Configure> でもう一度呼ばれる
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20 or h < 20:
            return
        _round_rect(self, 1, 1, w - 2, h - 2, self.radius, fill=theme.PANEL, outline=theme.BORDER)
        pad = 20
        inner = w - pad * 2
        y = 16
        title_color = theme.DANGER if self.tone == "danger" else theme.TEXT
        for text, font, color, gap in ((self.caption, self.f_caption, theme.MUTED, 4),
                                       (self.title, self._title_font(), title_color, 4),
                                       (self.subtitle, self.f_sub, theme.MUTED, 0)):
            if text:
                self.create_text(pad, y, text=_fit(text, font, inner), anchor="nw", fill=color, font=font)
                y += font.metrics("linespace") + gap
        if not self.metrics:
            return
        y += 12
        col_w = inner / 2
        row_h = self.f_label.metrics("linespace") + self.f_value.metrics("linespace") + 4
        for i, (label, value, strong) in enumerate(self.metrics):
            row, col = divmod(i, 2)
            if col == 0 and row > 0:
                y += row_h + 12
            x = pad + col * col_w
            self.create_text(x, y, text=label, anchor="nw", fill=theme.MUTED, font=self.f_label)
            self.create_text(x, y + self.f_label.metrics("linespace") + 4,
                             text=_fit(value, self.f_value, int(col_w) - 8), anchor="nw",
                             fill=theme.TEXT if strong else theme.MUTED, font=self.f_value)


class BarChart(_CanvasBox):
    """縦の棒グラフ。棒の上に値、下に項目名（長いときは斜め）。"""

    def __init__(self, master, height: int = 340, **kw):
        super().__init__(master, height=height, **kw)
        self.title = ""
        self.y_label = ""
        self.data: list[tuple[str, Number]] = []
        self.color: Callable[[int, float], str] = lambda i, t: theme.BAR
        self.empty = "表示するデータがありません。"
        self.f_title = tkfont.Font(family=theme.FAMILY, size=12, weight="bold")
        self.f_axis = tkfont.Font(family=theme.FAMILY, size=9)
        self.f_value = tkfont.Font(family=theme.FAMILY, size=9, weight="bold")

    def set(self, title: str, data: Sequence[tuple[str, Number]], y_label: str = "",
            color: Callable[[int, float], str] | None = None, empty: str | None = None) -> None:
        self.title, self.y_label, self.data = title, y_label, list(data)
        if color:
            self.color = color
        if empty:
            self.empty = empty
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        self.create_text(4, 4, text=self.title, anchor="nw", fill=theme.TEXT, font=self.f_title)
        if not self.data:
            self.create_text(w / 2, h / 2, text=self.empty, fill=theme.MUTED, font=self.f_axis)
            return
        labels = [str(lbl) for lbl, _ in self.data]
        values = [float(v) for _, v in self.data]
        vmax = max(max(values), 0)
        vmin = min(min(values), 0)
        ticks = nice_ticks(vmax if vmax > 0 else 1)
        top_v = ticks[-1]
        left = max(self.f_axis.measure(fmt_number(t)) for t in ticks) + self.f_axis.metrics("linespace") + 22
        n = len(self.data)
        slot_guess = (w - left - 16) / n
        widest = max(self.f_axis.measure(lbl) for lbl in labels)
        slanted = widest > slot_guess - 6
        bottom_space = 28 if not slanted else min(int(widest * 0.6) + 26, 130)
        top = self.f_title.metrics("linespace") + self.f_value.metrics("linespace") + 14
        right, bottom = w - 16, h - bottom_space
        if bottom - top < 40:
            return
        span = top_v - vmin if top_v - vmin > 0 else 1

        def y_of(v: float) -> float:
            return bottom - (v - vmin) / span * (bottom - top)

        for t in ticks:
            y = y_of(t)
            self.create_line(left, y, right, y, fill=theme.GRID)
            self.create_text(left - 8, y, text=fmt_number(t), anchor="e", fill=theme.MUTED, font=self.f_axis)
        if self.y_label:
            self.create_text(6 + self.f_axis.metrics("linespace") / 2, (top + bottom) / 2, text=self.y_label, angle=90, fill=theme.MUTED, font=self.f_axis)
        slot = (right - left) / n
        bar_w = max(6, min(90, slot * 0.78))
        zero = y_of(0)
        for i, (label, v) in enumerate(zip(labels, values)):
            cx = left + slot * (i + 0.5)
            t = (v / vmax) if vmax > 0 else 0
            y = y_of(v)
            self.create_rectangle(cx - bar_w / 2, min(y, zero), cx + bar_w / 2, max(y, zero),
                                  fill=self.color(i, t), outline="")
            self.create_text(cx, min(y, zero) - 4, text=fmt_number(v), anchor="s", fill=theme.TEXT, font=self.f_value)
            if slanted:
                self.create_text(cx + 4, bottom + 8, text=_fit(label, self.f_axis, 160), anchor="ne", angle=35,
                                 fill=theme.TEXT, font=self.f_axis)
            else:
                self.create_text(cx, bottom + 8, text=_fit(label, self.f_axis, int(slot) - 4), anchor="n",
                                 fill=theme.TEXT, font=self.f_axis)


class HBarChart(_CanvasBox):
    """横の棒グラフ。棒は同じ色。fixed_colors で、目立たせたい項目だけ色を変えられる。"""

    def __init__(self, master, height: int = 340, **kw):
        super().__init__(master, height=height, **kw)
        self.title = ""
        self.data: list[tuple[str, Number]] = []
        self.fixed: dict[str, str] = {}
        self.empty = "表示するデータがありません。"
        self.f_title = tkfont.Font(family=theme.FAMILY, size=12, weight="bold")
        self.f_axis = tkfont.Font(family=theme.FAMILY, size=9)
        self.f_value = tkfont.Font(family=theme.FAMILY, size=9, weight="bold")

    def set(self, title: str, data: Sequence[tuple[str, Number]],
            fixed_colors: dict[str, str] | None = None, empty: str | None = None) -> None:
        """fixed_colors で項目ごとの色を決められる（決めない項目は theme.BAR）。"""
        self.title, self.data = title, list(data)
        self.fixed = fixed_colors or {}
        if empty:
            self.empty = empty
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        self.create_text(4, 4, text=self.title, anchor="nw", fill=theme.TEXT, font=self.f_title)
        if not self.data:
            self.create_text(w / 2, h / 2, text=self.empty, fill=theme.MUTED, font=self.f_axis)
            return
        labels = [str(lbl) for lbl, _ in self.data]
        values = [float(v) for _, v in self.data]
        vmax = max(max(values), 1)
        label_w = min(max(self.f_axis.measure(lbl) for lbl in labels) + 12, int(w * 0.42))
        left, right, bottom = label_w + 8, w - 56, h - 10
        top = self.f_title.metrics("linespace") + 14
        row_h = min(40, (bottom - top) / len(values))
        bar_h = max(8, row_h * 0.68)
        for i, (label, v) in enumerate(zip(labels, values)):
            cy = top + row_h * (i + 0.5)
            t = v / vmax
            color = self.fixed.get(label) or theme.BAR
            x2 = left + (right - left) * t
            self.create_text(left - 8, cy, text=_fit(label, self.f_axis, label_w - 4), anchor="e",
                             fill=theme.TEXT, font=self.f_axis)
            self.create_rectangle(left, cy - bar_h / 2, max(left + 2, x2), cy + bar_h / 2, fill=color, outline="")
            self.create_text(max(left + 2, x2) + 6, cy, text=fmt_number(v), anchor="w", fill=theme.TEXT,
                             font=self.f_value)
