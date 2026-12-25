"""自定义 Tk 控件"""

import tkinter as tk

from lynkauto.ui import theme


def rounded(canvas, w, h, color, r):
    canvas.delete("surface")
    r = min(r, w / 2, h / 2)
    style = dict(fill=color, outline="", tags="surface")
    canvas.create_rectangle(r, 0, w-r, h, **style)
    canvas.create_rectangle(0, r, w, h-r, **style)
    for x in (0, w-2*r):
        for y in (0, h-2*r):
            canvas.create_oval(x, y, x+2*r, y+2*r, **style)
    canvas.tag_lower("surface")


class FlatButton(tk.Canvas):
    """自绘扁平按钮。

    Tk 9 在 macOS 上改用原生外观渲染 tk.Button，会忽略 bg，导致深色主题下按钮变白。
    这里用 Canvas + Label 实现，保留 configure(text/state/bg/fg/cursor) 接口。
    """

    def __init__(self, parent, text, command, font, bg, fg, hover, dis_bg, dis_fg,
                 padx=0, pady=0, width=None, cursor="hand2"):
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0, takefocus=0)
        self.bind("<Configure>", lambda e: self._paint())
        self.configure_focus_keys()
        self._command = command
        self._enabled = True
        self._hovered = False
        self._pressed = False
        self._normal_bg, self._normal_fg = bg, fg
        self._hover = hover
        self._dis_bg, self._dis_fg = dis_bg, dis_fg
        self._cursor = cursor
        self.label = tk.Label(
            self, text=text, font=font, bg=bg, fg=fg, padx=0, pady=0,
            bd=0, highlightthickness=0, cursor=cursor,
        )
        self.label.pack(padx=padx, pady=pady, expand=True)
        if width:
            self.label.configure(width=width)
        for widget in (self, self.label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<ButtonPress-1>", self._on_press)
            widget.bind("<ButtonRelease-1>", self._on_release)

    def configure_focus_keys(self):
        tk.Canvas.configure(self, takefocus=1)
        self.bind("<Return>", self._activate)
        self.bind("<space>", self._activate)
        self.bind("<FocusIn>", lambda e: self._paint())
        self.bind("<FocusOut>", lambda e: self._paint())

    def _activate(self, _event):
        if self._enabled and self._command:
            self._command()

    def _paint(self):
        if self._enabled:
            bg = self._hover if (self._hovered or self._pressed) else self._normal_bg
            fg, cur = self._normal_fg, self._cursor
        else:
            bg, fg, cur = self._dis_bg, self._dis_fg, "arrow"
        rounded(self, self.winfo_width(), self.winfo_height(), bg, 11)
        self.delete("focus")
        if self.focus_get() is self:
            self.create_line(12, self.winfo_height()-4, self.winfo_width()-12,
                             self.winfo_height()-4, fill=fg, width=2, tags="focus")
        self.label.configure(bg=bg, fg=fg, cursor=cur)

    def _on_enter(self, _e=None):
        if self._enabled:
            self._hovered = True
            self._paint()

    def _on_leave(self, _e=None):
        self._hovered = False
        self._pressed = False
        self._paint()

    def _on_press(self, _e=None):
        if self._enabled:
            self._pressed = True
            self._paint()

    def _on_release(self, event):
        if not self._enabled or not self._pressed:
            return
        self._pressed = False
        inside = (0 <= event.x <= event.widget.winfo_width()
                  and 0 <= event.y <= event.widget.winfo_height())
        self._paint()
        if inside and callable(self._command):
            self._command()

    def configure(self, **kw):
        state = kw.pop("state", None)
        text = kw.pop("text", None)
        bg = kw.pop("bg", None)
        fg = kw.pop("fg", None)
        hover = kw.pop("hover", None)
        command = kw.pop("command", None)
        cursor = kw.pop("cursor", None)
        if state is not None:
            self._enabled = str(state) not in ("disabled", "readonly")
        if command is not None:
            self._command = command
        if text is not None:
            self.label.configure(text=text)
        if hover is not None:
            self._hover = hover
        if cursor is not None:
            self._cursor = cursor
        if bg is not None:
            if self._enabled:
                self._normal_bg = bg
            else:
                self._dis_bg = bg
        if fg is not None:
            if self._enabled:
                self._normal_fg = fg
            else:
                self._dis_fg = fg
        self._paint()
        if kw:
            tk.Canvas.configure(self, **kw)

    config = configure

    def __getitem__(self, key):
        if key == "state":
            return "normal" if self._enabled else "disabled"
        return super().__getitem__(key)


class CheckToggle(tk.Frame):
    """深色主题复选框（原生 tk.Checkbutton 在 Tk 9 macOS 上会渲染成浅色方块）。"""

    def __init__(self, parent, text, variable, font, bg, fg):
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0, takefocus=0)
        self.variable = variable
        self._bg, self._fg = bg, fg
        self.canvas = tk.Canvas(self, width=42, height=24, bg=bg, highlightthickness=0, cursor="hand2")
        self.canvas.pack(side="left")
        self.label = tk.Label(self, text=text, font=font, bg=bg, fg=fg, cursor="hand2")
        self.label.pack(side="left", padx=(6, 0))
        self._trace = variable.trace_add("write", lambda *a: self._draw())
        for widget in (self, self.canvas, self.label):
            widget.bind("<Button-1>", self._toggle)
        self._draw()

    def _toggle(self, _e=None):
        self.variable.set(not bool(self.variable.get()))

    def _draw(self):
        c = self.canvas
        c.delete("all")
        on = bool(self.variable.get())
        rounded(c, 42, 24, theme.ACCENT if on else theme.OFF, 12)
        x = 21 if on else 3
        c.create_oval(x, 3, x+18, 21, fill=theme.BG if on else theme.TEXT, outline="")
