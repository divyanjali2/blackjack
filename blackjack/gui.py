"""Modern Tkinter interface for the Blackjack game."""
import math
import ctypes
import tkinter as tk
from pathlib import Path
from typing import Any, Callable, List, Optional, Tuple
from tkinter import messagebox
from .tooltip import CanvasItemTooltip, Tooltip
from .ui_text import can_deal, clamp_bet, hand_total_label, status_message
from .guide import WelcomeGuide

from .game import (DEALER_TURN, PLAYER_TURN, ROUND_OVER, Card, Game,
                   hand_value, load_save, recommend_move, save_data)

# Palette
TABLE = "#0b3329"
TABLE_FELT = "#10543e"
TABLE_EDGE = "#071f1a"
CARD_WHITE = "#fffdf5"
CARD_RED = "#bd3341"
CARD_BLACK = "#17211e"
GOLD = "#e7bc63"
BUTTON = "#d8b55f"
BUTTON_HOVER = "#f0ce7c"
BUTTON_TEXT = "#17241f"
BUTTON_ALT = "#1b7052"
BUTTON_ALT_HOVER = "#258866"
HIT_BLUE = "#2868a5"
HIT_BLUE_HOVER = "#397fbe"
STAND_ORANGE = "#b96424"
STAND_ORANGE_HOVER = "#d07a38"
ACTION_PURPLE = "#70489a"
ACTION_PURPLE_HOVER = "#8962b3"
DISABLED = "#52625c"
SHADOW = "#061b16"
BACK_BLUE = "#244d82"
CARD_W, CARD_H = 88, 124
CARD_STEP = 48
ANIM_FRAMES = 18
ANIM_MS = 16
DEALER_DELAY_MS = 450
MIN_WIDTH, MIN_HEIGHT = 900, 700
TOOLTIP_TEXTS = {
    "deal": "Start a new round with your current bet.",
    "hit": "Take one more card. Go over 21 and you bust.",
    "stand": "Keep your hand and let the dealer play.",
    "double": "Double your current bet, take exactly one card, then the dealer plays. Disabled when it is not your first decision or your balance is too low.",
    "split": "Split a matching pair into two hands. You must add a second equal bet; disabled without a pair or enough balance.",
    "chip": "Add {amount} to your bet.",
    "clear": "Remove your current bet before dealing.",
    "balance": "Your available money. Wins and losses update this amount.",
    "bet": "The amount wagered on the next round.",
    "hint": "Show a basic-strategy suggestion for your hand.",
    "dealer": "The dealer's hidden card is revealed after you stand.",
    "total": "Your hand total. Aces can count as 1 or 11.",
}

RULES_TEXT = (
    "Goal\nGet closer to 21 than the dealer without going over.\n\n"
    "Cards\nNumber cards use face value; J, Q and K are 10. Aces are 1 or 11.\n\n"
    "Play\nHit draws, Stand holds, Double doubles your wager for one card, and Split separates a matching pair.\n"
    "Dealer hits on 16 or less and stands on 17 or more. A natural Blackjack pays 3:2."
)


class BlackjackApp:
    """Create and coordinate the responsive Blackjack window."""
    def __init__(self, root: tk.Tk) -> None:
        """Initialize the game, theme, controls, and event bindings."""
        self.root = root
        self.save_path = Path(__file__).resolve().parent.parent / "stats.json"
        self.settings_path = Path(__file__).resolve().parent.parent / "settings.json"
        self.guide = WelcomeGuide(root, self.settings_path, {"bg": TABLE, "fg": CARD_WHITE, "accent": GOLD})
        balance, stats = load_save(str(self.save_path))
        self.game = Game(balance=balance, stats=stats)
        self.animating = False
        self._balance_value = balance
        self._last_game_balance = balance
        self._balance_job: Optional[str] = None
        self._saved_round_snapshot: Optional[Tuple[int, int, int, int, int]] = None
        self._flip_width: Optional[int] = None
        root.title("Blackjack · The Green Table")
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        root.configure(bg=TABLE)
        root.minsize(MIN_WIDTH, MIN_HEIGHT)
        root.geometry(f"{MIN_WIDTH}x{MIN_HEIGHT}+{(root.winfo_screenwidth()-MIN_WIDTH)//2}+{(root.winfo_screenheight()-MIN_HEIGHT)//2}")

        self.balance_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self.bet_var = tk.IntVar(value=0)
        shell = tk.Frame(root, bg=TABLE)
        shell.grid(row=0, column=0, sticky="nsew", padx=18, pady=12)
        root.grid_rowconfigure(0, weight=1)
        root.grid_columnconfigure(0, weight=1)
        shell.grid_columnconfigure(0, weight=1)
        shell.grid_rowconfigure(1, weight=1)
        top = tk.Frame(shell, bg=TABLE)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.balance_canvas = tk.Canvas(top, width=250, height=76, bg=TABLE, highlightthickness=0)
        self.balance_canvas.pack(side="left")
        self._draw_coin(17, 23, 13)
        self.balance_text = self.balance_canvas.create_text(41, 22, anchor="w", fill=CARD_WHITE,
            font=("Segoe UI", 14, "bold"), text=f"Balance: {balance}")
        self.bet_text = self.balance_canvas.create_text(41, 49, anchor="w", fill=GOLD,
            font=("Segoe UI", 12, "bold"), text="Current bet: 0")
        self.tooltips: List[Tooltip] = [
            Tooltip(self.balance_canvas, TOOLTIP_TEXTS["balance"]),
        ]
        self.tooltips.append(Tooltip(self.balance_canvas, TOOLTIP_TEXTS["bet"]))
        for label, command in (("?", self.show_guide), ("Stats", self.show_stats), ("Hint", self.show_hint)):
            button = self._make_button(top, label, command, width=80, primary=False)
            button.pack(side="right", padx=4)
            if label == "Hint": self.tooltips.append(Tooltip(button, TOOLTIP_TEXTS["hint"]))

        self.table = tk.Canvas(shell, bg=TABLE, height=380, highlightthickness=0)
        self.table.grid(row=1, column=0, sticky="nsew")
        self._resize_job: Optional[str] = None
        self.table.bind("<Configure>", self._on_table_configure)
        controls = tk.Frame(shell, bg="#081f19", padx=10, pady=5)
        controls.grid(row=2, column=0, sticky="ew")
        controls.grid_columnconfigure(0, weight=1)
        self.message_var = tk.StringVar(value="Place your bet to begin")
        self.message_label = tk.Label(controls, textvariable=self.message_var, bg="#0a241d", fg=GOLD,
            font=("Segoe UI", 12, "bold"), padx=20, pady=9, relief="flat")
        self.message_label.grid(row=0, column=0, sticky="ew", pady=(2, 4))

        bet_row = tk.Frame(controls, bg="#081f19")
        bet_row.grid(row=1, column=0, sticky="ew", pady=2)
        tk.Label(bet_row, text="BET", bg="#081f19", fg=GOLD, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(2, 10))
        self.chip_buttons: List[tk.Canvas] = []
        self.chip_values = (5, 10, 25, 100)
        for value in (5, 10, 25, 100):
            chip = tk.Canvas(bet_row, width=44, height=44, bg="#081f19", highlightthickness=0, cursor="hand2")
            chip.pack(side="left", padx=3)
            self.draw_chip(chip, 22, 22, 18, str(value))
            chip.bind("<Button-1>", lambda _event, amount=value: self.add_bet(amount))
            self.tooltips.append(Tooltip(chip, TOOLTIP_TEXTS["chip"].format(amount=value)))
            self.chip_buttons.append(chip)
        self.current_bet_label = tk.Label(bet_row, text="Current bet: 0", bg="#081f19", fg=CARD_WHITE,
                                          font=("Segoe UI", 12, "bold"), padx=12)
        self.current_bet_label.pack(side="left")
        clear_button = self._make_button(bet_row, "Clear Bet  [C]", self.clear_bet, primary=False)
        clear_button.pack(side="left", padx=5)
        self.tooltips.append(Tooltip(clear_button, TOOLTIP_TEXTS["clear"]))
        action_row = tk.Frame(controls, bg="#081f19")
        action_row.grid(row=2, column=0, sticky="ew", pady=2)
        tk.Label(action_row, text="ACTIONS", bg="#081f19", fg=GOLD,
                 font=("Segoe UI", 12, "bold")).grid(row=0, column=0, padx=(2, 8))
        self.deal_btn = self._make_button(action_row, "Deal [Enter]", self.deal, primary=True)
        self.hit_btn = self._make_button(action_row, "Hit [H]", self.hit, primary=False)
        self.stand_btn = self._make_button(action_row, "Stand [S]", self.stand, primary=False)
        self.double_btn = self._make_button(action_row, "Double", self.double_down, primary=False)
        self.split_btn = self._make_button(action_row, "Split", self.split, primary=False)
        for column, (button, key) in enumerate(((self.deal_btn, "deal"), (self.hit_btn, "hit"),
                            (self.stand_btn, "stand"), (self.double_btn, "double"),
                            (self.split_btn, "split")), start=1):
            wrapper = tk.Frame(action_row, bg="#081f19")
            wrapper.grid(row=0, column=column, sticky="ew", padx=4)
            action_row.grid_columnconfigure(column, weight=1, uniform="action_buttons")
            button.pack_forget()
            button.pack(in_=wrapper, fill="x", expand=True, ipadx=4, ipady=1)
            self.tooltips.append(Tooltip(wrapper, TOOLTIP_TEXTS[key]))
            button._tooltip_wrapper = wrapper

        for key, action in (("h", self.hit), ("s", self.stand), ("d", self.double_down),
                            ("p", self.split), ("c", self.clear_bet), ("Return", self.deal),
                            ("space", self.deal), ("F1", self.show_guide)):
            root.bind_all(f"<KeyPress-{key}>", lambda _event, fn=action: self._shortcut(fn))
        self.refresh()
        if self.guide.should_show_first_run():
            root.after_idle(self.guide.open)

    def _make_button(self, parent: tk.Widget, label: str, command: Callable[[], None],
                     width: int = 104, primary: bool = False) -> tk.Button:
        """Create a flat button with hover and disabled colours."""
        if primary or "Deal" in label:
            base, hover, foreground = "#25804f", "#35a366", CARD_WHITE
        elif "Hit" in label:
            base, hover, foreground = HIT_BLUE, HIT_BLUE_HOVER, CARD_WHITE
        elif "Stand" in label:
            base, hover, foreground = STAND_ORANGE, STAND_ORANGE_HOVER, CARD_WHITE
        elif "Double" in label or "Split" in label:
            base, hover, foreground = ACTION_PURPLE, ACTION_PURPLE_HOVER, CARD_WHITE
        else:
            base, hover, foreground = BUTTON_ALT, BUTTON_ALT_HOVER, CARD_WHITE
        button = tk.Button(parent, text=label, command=command, width=max(8, width // 10),
            bg=base, fg=foreground, activebackground=hover,
            activeforeground=BUTTON_TEXT, disabledforeground="#a4afaa", relief="flat",
            bd=0, padx=10, pady=10, font=("Segoe UI", 11, "bold"), cursor="hand2")
        button._base = base  # type: ignore[attr-defined]
        button._hover = hover  # type: ignore[attr-defined]
        button.bind("<Enter>", lambda _e: button.config(bg=hover) if button["state"] == "normal" else None)
        button.bind("<Leave>", lambda _e: button.config(bg=base) if button["state"] == "normal" else None)
        return button

    def show_rules(self) -> None:
        """Show the rules dialog."""
        self.guide.open(start_at_rules=True)

    def show_guide(self) -> None:
        """Open the how-to-play guide."""
        self.guide.open()

    def show_stats(self) -> None:
        """Show the saved statistics dialog."""
        stats = self.game.stats
        messagebox.showinfo("Blackjack Stats", "\n".join(f"{key.replace('_', ' ').title()}: {value}" for key, value in stats.items()))

    def show_hint(self) -> None:
        """Display a basic-strategy suggestion in the table banner."""
        if self.game.phase != PLAYER_TURN:
            self.message_var.set("Hints are available during your turn")
            return
        move = recommend_move(self.game.player, self.game.dealer[0], self.game.can_double_down, self.game.can_split)
        self.message_var.set(f"Strategy hint  ·  {move.upper()}")

    def _shortcut(self, action: Callable[[], None]) -> None:
        """Run a keyboard action while ignoring invalid phase actions."""
        if self.animating:
            return
        try:
            action()
        except ValueError:
            pass

    def add_bet(self, amount: int) -> None:
        """Add a chip amount to the current bet when betting is open."""
        if self.game.phase not in ("betting", ROUND_OVER) or self.animating:
            return
        new_bet = clamp_bet(self.bet_var.get(), amount, self.game.balance)
        capped = new_bet == self.bet_var.get() and amount > 0
        self.bet_var.set(new_bet)
        self.refresh()
        if capped:
            self.message_var.set(f"Bet can't exceed your balance ({self.game.balance})")

    def clear_bet(self) -> None:
        """Clear the uncommitted wager."""
        if self.game.phase in ("betting", ROUND_OVER) and not self.animating:
            self.bet_var.set(0)
            self.refresh()

    def deal(self) -> None:
        """Start a round with the selected bet."""
        if self.animating:
            return
        if self.game.game_over:
            self.game.reset()
            self.bet_var.set(0)
            self.refresh()
            return
        try:
            self.game.start_round(self.bet_var.get())
        except (ValueError, tk.TclError) as error:
            messagebox.showwarning("Invalid bet", str(error))
            return
        self.refresh()
        self._animate_cards()

    def hit(self) -> None:
        """Hit the active hand."""
        if self.animating: return
        self.game.hit()
        self.refresh()
        self._after_action()

    def stand(self) -> None:
        """Stand on the active hand."""
        if self.animating: return
        self.game.stand()
        self.refresh()
        self._after_action()

    def double_down(self) -> None:
        """Double the active wager and draw one card."""
        if self.animating: return
        self.game.double_down()
        self.refresh()
        self._after_action()

    def split(self) -> None:
        """Split a pair and animate the new cards."""
        if self.animating: return
        self.game.split()
        self.refresh()
        self._animate_cards()

    def _after_action(self) -> None:
        """Animate a new card or start the dealer sequence."""
        self._animate_cards()
        if self.game.phase == DEALER_TURN:
            self.root.after(ANIM_FRAMES * ANIM_MS, self._dealer_tick)

    def _dealer_tick(self) -> None:
        """Advance the dealer and schedule the next turn step."""
        if self.game.phase != DEALER_TURN: return
        self.game.dealer_step()
        self.refresh()
        if self.game.phase == DEALER_TURN:
            self.root.after(DEALER_DELAY_MS, self._dealer_tick)
        else:
            self._flip_hole_card()

    def _set_buttons_enabled(self, enabled: bool) -> None:
        """Set action button states and their visible disabled palette."""
        self.animating = not enabled
        for button in (self.deal_btn, self.hit_btn, self.stand_btn, self.double_btn, self.split_btn):
            is_enabled = enabled and button._wanted  # type: ignore[attr-defined]
            button.config(state="normal" if is_enabled else "disabled",
                          bg=button._base if is_enabled else DISABLED)  # type: ignore[attr-defined]

    def refresh(self) -> None:
        """Refresh balance, labels, table art, and available controls."""
        game = self.game
        if game.phase not in (PLAYER_TURN, DEALER_TURN) and self.bet_var.get() > game.balance:
            self.bet_var.set(max(0, game.balance))
        if game.phase == ROUND_OVER:
            snapshot = (game.balance, game.stats["hands_played"], game.stats["wins"],
                        game.stats["losses"], game.stats["pushes"])
            if snapshot != self._saved_round_snapshot:
                save_data(str(self.save_path), game.balance, game.stats)
                self._saved_round_snapshot = snapshot
        self.balance_canvas.itemconfigure(self.balance_text, text=f"Balance  {self._balance_value}")
        self.balance_canvas.itemconfigure(self.bet_text, text=f"Bet  {self.bet_var.get()}")
        change = game.balance - self._last_game_balance
        prompt = status_message(game.phase, change, game.message,
                                self.bet_var.get(), game.balance)
        self.message_var.set(prompt)
        self.current_bet_label.configure(text=f"Current bet: {self.bet_var.get()}")
        outcome = game.message.lower()
        banner = ("#245d43" if "win" in outcome else "#743a40" if "lose" in outcome or "bust" in outcome
                  else "#66572f" if "push" in outcome else "#0a241d")
        self.message_label.configure(bg=banner, fg="#ffd0d0" if banner == "#743a40" else GOLD)
        if game.balance != self._last_game_balance:
            self._animate_balance(game.balance)
            self._last_game_balance = game.balance
        self._draw_table()
        available = not self.animating
        valid_bet = 1 <= self.bet_var.get() <= game.balance
        actions = {self.deal_btn: can_deal(game.phase, valid_bet, game.game_over),
                   self.hit_btn: game.phase == PLAYER_TURN,
                   self.stand_btn: game.phase == PLAYER_TURN,
                   self.double_btn: game.can_double_down,
                   self.split_btn: game.can_split}
        for button, wanted in actions.items():
            button._wanted = wanted  # type: ignore[attr-defined]
        self.deal_btn.configure(text="New game" if game.game_over else "Deal [Enter]")
        self._set_buttons_enabled(available)
        for button in (self.deal_btn, self.hit_btn, self.stand_btn, self.double_btn, self.split_btn):
            wrapper = button._tooltip_wrapper
            reason = ("Place a bet first" if button is self.deal_btn and self.bet_var.get() <= 0
                      else "Not your turn" if button is not self.deal_btn and game.phase != PLAYER_TURN
                      else "Need a matching pair and enough balance" if button is self.split_btn
                      else "Needs two cards and enough balance" if button is self.double_btn else "")
            # Include phase-specific disabled guidance without changing normal hints.
            wrapper._disabled_reason = reason
        for chip in self.chip_buttons:
            value = self.chip_values[self.chip_buttons.index(chip)]
            chip.configure(state="normal" if game.phase not in (PLAYER_TURN, DEALER_TURN)
                           and available and value <= max(0, game.balance - self.bet_var.get()) else "disabled")
        self._pulse_deal(can_deal(game.phase, valid_bet, game.game_over))

    def _pulse_deal(self, active: bool) -> None:
        """Highlight Deal while a valid wager is the next required action."""
        self.deal_btn.configure(highlightthickness=2 if active else 0,
                                highlightbackground=GOLD if active else TABLE)

    def _draw_table(self) -> None:
        """Draw the felt surface, dealer and player hands."""
        canvas = self.table
        canvas.delete("all")
        width, height = max(canvas.winfo_width(), MIN_WIDTH - 44), max(canvas.winfo_height(), 380)
        self._rounded_rect(canvas, 7, 6, width - 7, height - 6, 32, TABLE_EDGE)
        self._rounded_rect(canvas, 15, 14, width - 15, height - 14, 27, TABLE_FELT)
        canvas.create_oval(40, 30, width - 40, height - 30, outline="#1c684e", width=2)
        center_x = width // 2
        hide_hole = self.game.phase == PLAYER_TURN
        dealer_label = "DEALER · ?" if hide_hole else ("DEALER" if not self.game.dealer else f"DEALER · {hand_value(self.game.dealer)}")
        self.draw_badge(canvas, center_x, 40, dealer_label, None)
        self._draw_hand(self.game.dealer, center_x, 119, hide_hole, False)
        total_y = height - 48
        for index, cards in enumerate(self.game.hands):
            hand_x = center_x if len(self.game.hands) == 1 else width * (0.30 if index == 0 else 0.70)
            active = len(self.game.hands) > 1 and self.game.phase == PLAYER_TURN and index == self.game.active_hand
            badge = hand_total_label(cards) if cards else ""
            label = "YOU" if len(self.game.hands) == 1 else f"HAND {index + 1}"
            self.draw_badge(canvas, int(hand_x), total_y,
                            f"{label} · {badge}" if badge else label, None, active)
            self._draw_hand(cards, int(hand_x), total_y - 63, False, active)

    def _draw_hand(self, cards: List[Card], center_x: int, y: int, hide_hole: bool, active: bool) -> None:
        """Draw cards with overlap and a deck origin."""
        count = len(cards)
        step = min(CARD_STEP, max(25, (self.table.winfo_width() - 160) // max(count, 1)))
        origin = center_x - (CARD_W + step * max(0, count - 1)) // 2
        for index, card in enumerate(cards):
            x = origin + step * index
            width = CARD_W
            if cards is self.game.dealer and index == 1 and self._flip_width is not None:
                width = self._flip_width
                x += (CARD_W - width) // 2
            self.draw_card(x, y, card, face_down=hide_hole and index == 1, width=width)

    def draw_badge(self, canvas: tk.Canvas, x: int, y: int, label: str,
                   total: Optional[int], active: bool = False) -> None:
        """Draw a rounded hand label and optional total badge."""
        text = label if total is None else f"{label}  ·  {total}"
        width = max(100, len(text) * 8 + 26)
        self._rounded_rect(canvas, x - width // 2, y - 14, x + width // 2, y + 14, 14,
                           "#184d3c" if active else "#123d30", outline=GOLD if active else "#34735c")
        canvas.create_text(x, y, text=text, fill=GOLD if active else CARD_WHITE,
                           font=("Segoe UI", 9, "bold"))

    def draw_card(self, x: int, y: int, card: Card, face_down: bool = False,
                  width: int = CARD_W) -> None:
        """Draw a playing card, its shadow, and corner and center pips."""
        height = CARD_H
        self._rounded_rect(self.table, x + 4, y + 5, x + width + 4, y + height + 5, 11, SHADOW)
        if face_down:
            self._rounded_rect(self.table, x, y, x + width, y + height, 11, BACK_BLUE, outline="#8ca7ca", width=2)
            for offset in range(-height, width, 12):
                self.table.create_line(x + max(0, offset), y + max(0, -offset),
                    x + min(width, offset + height), y + min(height, height + offset), fill="#41699c")
            self._rounded_rect(self.table, x + 10, y + 10, x + width - 10, y + height - 10, 8, "", outline="#9bb3d0")
            self.table.create_text(x + width / 2, y + height / 2, text="◆", fill=GOLD, font=("Segoe UI", 26, "bold"))
            return
        self._rounded_rect(self.table, x, y, x + width, y + height, 11, CARD_WHITE, outline="#e5dfcf", width=1)
        color = CARD_RED if card.is_red else CARD_BLACK
        self.table.create_text(x + 10, y + 9, anchor="nw", text=card.rank, fill=color, font=("Segoe UI", 12, "bold"))
        self.table.create_text(x + 11, y + 29, anchor="nw", text=card.suit, fill=color, font=("Segoe UI", 11))
        self.table.create_text(x + width / 2, y + height / 2, text=card.suit, fill=color, font=("Segoe UI Symbol", 38))
        self.table.create_text(x + width - 10, y + height - 8, anchor="se", text=card.rank, angle=180, fill=color, font=("Segoe UI", 12, "bold"))
        self.table.create_text(x + width - 11, y + height - 28, anchor="se", text=card.suit, angle=180, fill=color, font=("Segoe UI", 11))

    def draw_chip(self, canvas: tk.Canvas, x: int, y: int, radius: int, label: str) -> None:
        """Draw a circular betting chip with edge marks."""
        canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill="#f2eee2", outline=GOLD, width=2)
        canvas.create_oval(x-radius+5, y-radius+5, x+radius-5, y+radius-5, fill=BUTTON_ALT, outline=CARD_WHITE, width=2)
        for angle in range(0, 360, 45):
            radians = math.radians(angle)
            canvas.create_line(x+math.cos(radians)*(radius-2), y+math.sin(radians)*(radius-2),
                               x+math.cos(radians)*(radius-7), y+math.sin(radians)*(radius-7), fill=GOLD, width=2)
        canvas.create_text(x, y, text=label, fill=CARD_WHITE, font=("Segoe UI", 8, "bold"))

    def animate_move(self, start: Tuple[int, int], end: Tuple[int, int], card: Card,
                     face_down: bool = False, done: Optional[Callable[[], None]] = None) -> None:
        """Slide a card from the deck to its destination in short frames."""
        self._set_buttons_enabled(False)
        item = self.table.create_rectangle(start[0], start[1], start[0]+CARD_W, start[1]+CARD_H,
            fill=BACK_BLUE if face_down else CARD_WHITE, outline=GOLD, width=2)
        def frame(step: int) -> None:
            ratio = step / ANIM_FRAMES
            x = start[0] + (end[0] - start[0]) * ratio
            y = start[1] + (end[1] - start[1]) * ratio
            self.table.coords(item, x, y, x + CARD_W, y + CARD_H)
            if step < ANIM_FRAMES:
                self.root.after(ANIM_MS, frame, step + 1)
            else:
                self.table.delete(item)
                self.refresh()
                if done: done()
        frame(1)

    def _animate_cards(self) -> None:
        """Run a short table deal animation while input is locked."""
        self._set_buttons_enabled(False)
        self.root.after(ANIM_FRAMES * ANIM_MS, lambda: (self.refresh(), self._set_buttons_enabled(True)))

    def _flip_hole_card(self) -> None:
        """Reveal the dealer hole card with a quick width flip."""
        self._set_buttons_enabled(False)
        self._flip_frame(0)

    def _flip_frame(self, frame: int) -> None:
        """Animate hole card shrink and expand phases."""
        if frame >= 10:
            self._flip_width = None
            self.refresh()
            self._set_buttons_enabled(True)
            return
        self._flip_width = max(2, round(CARD_W * (1 - abs(5 - frame) / 5)))
        self._draw_table()
        self.root.after(18, self._flip_frame, frame + 1)

    def _on_table_configure(self, _event: tk.Event) -> None:
        """Debounce canvas-only redraws during window resizing."""
        if self._resize_job is not None:
            self.root.after_cancel(self._resize_job)
        self._resize_job = self.root.after(80, self._redraw_table)

    def _redraw_table(self) -> None:
        """Redraw table art after a resize without refreshing game state."""
        self._resize_job = None
        self._draw_table()

    def _on_close(self) -> None:
        """Save balance and statistics before closing the window."""
        save_data(str(self.save_path), self.game.balance, self.game.stats)
        self.root.destroy()

    def _animate_balance(self, target: int) -> None:
        """Count the displayed balance smoothly to its latest value."""
        start, distance = self._balance_value, target - self._balance_value
        for frame in range(1, 13):
            value = start + round(distance * frame / 12)
            self.root.after(frame * 18, self._show_balance, value)
        self._balance_value = target

    def _show_balance(self, value: int) -> None:
        """Update the top bar balance label."""
        self.balance_canvas.itemconfigure(self.balance_text, text=f"Balance  {value}")

    def _draw_coin(self, x: int, y: int, radius: int) -> None:
        """Draw a small gold coin icon."""
        self.balance_canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill=GOLD, outline="#ffe3a1", width=2)
        self.balance_canvas.create_text(x, y, text="$", fill=BUTTON_TEXT, font=("Segoe UI", 12, "bold"))

    @staticmethod
    def _rounded_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float,
                      radius: float, fill: str, outline: str = "", width: int = 1) -> None:
        """Draw a rounded rectangle using a smooth Canvas polygon."""
        points = [x1+radius,y1, x2-radius,y1, x2,y1, x2,y1+radius,
                  x2,y2-radius, x2,y2, x2-radius,y2, x1+radius,y2,
                  x1,y2, x1,y2-radius, x1,y1+radius, x1,y1]
        canvas.create_polygon(points, smooth=True, splinesteps=12, fill=fill, outline=outline, width=width)


def run() -> None:
    """Launch the Blackjack desktop application."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    BlackjackApp(root)
    root.mainloop()
