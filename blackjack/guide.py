"""First-run, Tkinter-only Blackjack guide dialog."""
import json
import tkinter as tk
from pathlib import Path
from typing import Callable, List

GUIDE_BG = "#103c2e"
GUIDE_FG = "#fffdf5"
GUIDE_ACCENT = "#e7bc63"
GUIDE_STEPS = [
    ("Goal", "Get closer to 21 than the dealer without going over."),
    ("Card values", "2–10 use face value. J, Q and K are 10. An Ace is 1 or 11."),
    ("Your moves", "Hit: take a card. Stand: hold. Double: double your bet for one card. Split: play a matching pair as two hands."),
    ("How to start", "Choose a bet with the chips, then press Deal."),
]
PAYOUTS_TEXT = "Blackjack pays 3:2. A regular win pays 1:1. A push returns your bet. The dealer hits until reaching 17."


class WelcomeGuide:
    """Present a modal step-by-step guide and persist its preference."""
    def __init__(self, parent: tk.Tk, settings_path: Path,
                 palette: dict) -> None:
        """Create the guide and load its visibility preference."""
        self.parent = parent
        self.settings_path = settings_path
        self.palette = palette
        self.index = 0
        self.window: tk.Toplevel
        self.show_page: Callable[[int], None]
        self.dont_show: tk.BooleanVar

    def should_show_first_run(self) -> bool:
        """Return false only when valid settings hide the welcome guide."""
        try:
            with self.settings_path.open("r", encoding="utf-8") as stream:
                return not bool(json.load(stream).get("hide_welcome", False))
        except (OSError, ValueError, TypeError, AttributeError):
            return True

    def save_preference(self) -> None:
        """Persist the checkbox selection to settings.json."""
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        with self.settings_path.open("w", encoding="utf-8") as stream:
            json.dump({"hide_welcome": bool(self.dont_show.get())}, stream, indent=2)

    def open(self, start_at_rules: bool = False) -> None:
        """Open the centered modal guide, optionally on its Rules page."""
        window = tk.Toplevel(self.parent)
        self.window = window
        window.title("How to Play Blackjack")
        window.configure(bg=GUIDE_BG)
        window.transient(self.parent)
        window.grab_set()
        width, height = 500, 360
        x = (window.winfo_screenwidth() - width) // 2
        y = (window.winfo_screenheight() - height) // 2
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.resizable(False, False)
        self.index = len(GUIDE_STEPS) if start_at_rules else 0
        tk.Label(window, text="HOW TO PLAY", bg=GUIDE_BG, fg=GUIDE_ACCENT,
                 font=("Segoe UI", 15, "bold")).pack(pady=(24, 8))
        self.heading = tk.Label(window, bg=GUIDE_BG, fg=GUIDE_FG, font=("Segoe UI", 14, "bold"))
        self.heading.pack(pady=(10, 4))
        self.body = tk.Label(window, bg=GUIDE_BG, fg=GUIDE_FG, justify="center",
                             wraplength=410, font=("Segoe UI", 12), padx=24, pady=8)
        self.body.pack(fill="x", expand=True)
        self.dont_show = tk.BooleanVar(value=False)
        tk.Checkbutton(window, text="Don't show again", variable=self.dont_show,
                       bg=GUIDE_BG, fg=GUIDE_FG, selectcolor="#1b7052",
                       activebackground=GUIDE_BG, font=("Segoe UI", 10)).pack(pady=4)
        actions = tk.Frame(window, bg=GUIDE_BG)
        actions.pack(pady=(6, 20))
        tk.Button(actions, text="Back", command=lambda: self.show_page(self.index - 1)).pack(side="left", padx=5)
        self.next_button = tk.Button(actions, text="Next", command=self._next)
        self.next_button.pack(side="left", padx=5)
        tk.Button(actions, text="Skip", command=self._close).pack(side="left", padx=5)
        self.show_page = self._show_page
        self._show_page(self.index)
        window.protocol("WM_DELETE_WINDOW", self._close)

    def _show_page(self, index: int) -> None:
        """Render a guide step or the payouts rules page."""
        self.index = max(0, min(index, len(GUIDE_STEPS)))
        if self.index == len(GUIDE_STEPS):
            self.heading.configure(text="Rules and payouts")
            self.body.configure(text=PAYOUTS_TEXT)
            self.next_button.configure(text="Done")
        else:
            title, body = GUIDE_STEPS[self.index]
            self.heading.configure(text=f"{self.index + 1} / {len(GUIDE_STEPS)}  ·  {title}")
            self.body.configure(text=body)
            self.next_button.configure(text="Next")

    def _next(self) -> None:
        """Advance one page or close at the end."""
        if self.index >= len(GUIDE_STEPS):
            self._close()
        else:
            self._show_page(self.index + 1)

    def _close(self) -> None:
        """Save preferences and close the modal guide."""
        if self.dont_show.get():
            self.save_preference()
        self.window.grab_release()
        self.window.destroy()
