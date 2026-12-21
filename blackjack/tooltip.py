"""Reusable hover tooltips for Tkinter widgets and Canvas items."""
import tkinter as tk
from typing import Dict, Optional

TOOLTIP_BG = "#122a22"
TOOLTIP_FG = "#f6f3e8"
TOOLTIP_DELAY_MS = 400
TOOLTIP_MAX_WIDTH = 260
TOOLTIP_OFFSET = (14, 18)


class Tooltip:
    """Show a delayed, screen-clamped tooltip for a widget."""
    def __init__(self, widget: tk.Widget, text: str) -> None:
        """Attach tooltip events to a widget."""
        self.widget = widget
        self.text = text
        self._job: Optional[str] = None
        self._window: Optional[tk.Toplevel] = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def _schedule(self, event: tk.Event) -> None:
        """Schedule a tooltip near the pointer."""
        self.hide()
        self._job = self.widget.after(TOOLTIP_DELAY_MS, lambda: self.show(event.x_root, event.y_root))

    def show(self, pointer_x: int, pointer_y: int) -> None:
        """Create a wrapped tooltip and clamp it within the screen."""
        self._job = None
        if not self.widget.winfo_exists() or not self.text:
            return
        window = tk.Toplevel(self.widget)
        window.withdraw()
        window.overrideredirect(True)
        window.configure(bg=TOOLTIP_BG)
        label = tk.Label(window, text=self.text, bg=TOOLTIP_BG, fg=TOOLTIP_FG,
                         justify="left", wraplength=TOOLTIP_MAX_WIDTH,
                         padx=10, pady=7, font=("Segoe UI", 10))
        label.pack()
        window.update_idletasks()
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        screen_w, screen_h = window.winfo_screenwidth(), window.winfo_screenheight()
        x = min(pointer_x + TOOLTIP_OFFSET[0], screen_w - width - 6)
        y = min(pointer_y + TOOLTIP_OFFSET[1], screen_h - height - 6)
        window.geometry(f"+{max(6, x)}+{max(6, y)}")
        window.deiconify()
        self._window = window

    def hide(self, _event: Optional[tk.Event] = None) -> None:
        """Cancel pending display and remove any visible tooltip."""
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None
        if self._window is not None:
            self._window.destroy()
            self._window = None


class CanvasItemTooltip:
    """Attach delayed tooltips to tagged Canvas items."""
    def __init__(self, canvas: tk.Canvas, tag: str, text: str) -> None:
        """Bind enter, leave, and click handlers for a Canvas tag."""
        self.canvas = canvas
        self.tooltip = Tooltip.__new__(Tooltip)
        self.tooltip.widget = canvas
        self.tooltip.text = text
        self.tooltip._job = None
        self.tooltip._window = None
        canvas.tag_bind(tag, "<Enter>", self._enter)
        canvas.tag_bind(tag, "<Leave>", self.tooltip.hide)
        canvas.tag_bind(tag, "<ButtonPress>", self.tooltip.hide)

    def _enter(self, event: tk.Event) -> None:
        """Schedule the tag tooltip near the pointer."""
        self.tooltip.hide()
        self.tooltip._job = self.canvas.after(TOOLTIP_DELAY_MS,
            lambda: self.tooltip.show(event.x_root, event.y_root))
