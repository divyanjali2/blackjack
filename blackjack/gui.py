"""Tkinter user interface for Blackjack."""
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
from typing import Any

from .game import (BETTING, DEALER_TURN, PLAYER_TURN, ROUND_OVER, Game,
                   hand_value, load_save, save_data, recommend_move)

TABLE = "#0b6e4f"
CARD_W, CARD_H = 76, 108
DEALER_DELAY_MS = 700

RULES_TEXT = (
    "Goal\n"
    "Get a hand closer to 21 than the dealer without going over.\n\n"
    "Card values\n"
    "- Number cards: face value\n"
    "- J, Q, and K: 10\n"
    "- Ace: 11, or 1 if 11 would make the hand bust\n\n"
    "Play\n"
    "- Hit takes another card.\n"
    "- Stand keeps your current hand.\n"
    "- Going over 21 is a bust and loses the bet.\n"
    "- The dealer hits on 16 or less and stands on 17 or more.\n\n"
    "Winning\n"
    "- A natural Blackjack (21 with two cards) pays 1.5x.\n"
    "- Beat the dealer to win an amount equal to your bet.\n"
    "- A tie is a push: your bet is returned.\n"
    "- If the dealer busts, you win unless you already busted."
)


class BlackjackApp:
    """Tkinter interface for playing Blackjack."""
    def __init__(self, root: tk.Tk) -> None:
        """Build the game window and connect it to game state."""
        self.root = root
        self.save_path = Path(__file__).resolve().parent.parent / "stats.json"
        balance, stats = load_save(self.save_path)
        self.game = Game(balance=balance, stats=stats)
        root.title("Blackjack")
        root.configure(bg=TABLE)
        root.resizable(False, False)

        self.balance_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self.bet_var = tk.IntVar(value=10)

        top = tk.Frame(root, bg=TABLE)
        top.pack(fill="x", padx=16, pady=(12, 0))
        tk.Label(top, textvariable=self.balance_var, bg=TABLE, fg="white",
                 font=("Helvetica", 14, "bold")).pack(side="left")
        tk.Button(top, text="Rules", width=8, command=self.show_rules).pack(
            side="right"
        )
        tk.Button(top, text="Stats", width=8, command=self.show_stats).pack(
            side="right", padx=6
        )
        tk.Button(top, text="Hint", width=8, command=self.show_hint).pack(
            side="right", padx=6
        )

        self.canvas = tk.Canvas(root, width=560, height=330, bg=TABLE,
                                highlightthickness=0)
        self.canvas.pack(padx=16, pady=8)

        tk.Label(root, textvariable=self.status_var, bg=TABLE, fg="#ffe066",
                 font=("Helvetica", 15, "bold")).pack(pady=(0, 8))

        controls = tk.Frame(root, bg=TABLE)
        controls.pack(pady=(0, 14))
        tk.Label(controls, text="Bet:", bg=TABLE, fg="white").pack(side="left")
        self.bet_spin = tk.Spinbox(controls, from_=1, to=1000, width=5,
                                   textvariable=self.bet_var)
        self.bet_spin.pack(side="left", padx=(4, 12))
        for amount in (5, 10, 25):
            tk.Button(controls, text=str(amount), width=3,
                      command=lambda value=amount: self.bet_var.set(value)).pack(side="left", padx=2)
        self.deal_btn = tk.Button(controls, text="Deal", width=8,
                                  command=self.deal)
        self.hit_btn = tk.Button(controls, text="Hit", width=8,
                                 command=self.hit)
        self.stand_btn = tk.Button(controls, text="Stand", width=8,
                                   command=self.stand)
        self.double_btn = tk.Button(controls, text="Double", width=8,
                                    command=self.double_down)
        self.split_btn = tk.Button(controls, text="Split", width=8,
                                   command=self.split)
        for b in (self.deal_btn, self.hit_btn, self.stand_btn, self.double_btn,
                  self.split_btn):
            b.pack(side="left", padx=4)

        root.bind_all("<KeyPress-h>", lambda event: self._shortcut(self.hit))
        root.bind_all("<KeyPress-H>", lambda event: self._shortcut(self.hit))
        root.bind_all("<KeyPress-s>", lambda event: self._shortcut(self.stand))
        root.bind_all("<KeyPress-S>", lambda event: self._shortcut(self.stand))
        root.bind_all("<KeyPress-d>", lambda event: self._shortcut(self.double_down))
        root.bind_all("<KeyPress-D>", lambda event: self._shortcut(self.double_down))
        root.bind_all("<KeyPress-p>", lambda event: self._shortcut(self.split))
        root.bind_all("<KeyPress-P>", lambda event: self._shortcut(self.split))
        root.bind_all("<Return>", lambda event: self._shortcut(self.deal))

        self.refresh()

    def show_rules(self) -> None:
        """Show the built-in rules."""
        messagebox.showinfo("Blackjack Rules", RULES_TEXT)

    def show_stats(self) -> None:
        """Show saved game statistics."""
        stats = self.game.stats
        messagebox.showinfo("Blackjack Stats", "\n".join((
            f"Hands played: {stats['hands_played']}", f"Wins: {stats['wins']}",
            f"Losses: {stats['losses']}", f"Pushes: {stats['pushes']}",
            f"Biggest win: {stats['biggest_win']}")))

    def show_hint(self) -> None:
        """Display the recommended move during the player's turn."""
        g = self.game
        if g.phase != PLAYER_TURN:
            self.status_var.set("Hint is available during your turn.")
            return
        suggestion = recommend_move(g.player, g.dealer[0], g.can_double_down, g.can_split)
        self.status_var.set(f"Hint: {suggestion.capitalize()}")

    @staticmethod
    def _shortcut(action: Any) -> None:
        try:
            action()
        except ValueError:
            pass

    # ----- actions -----
    def deal(self) -> None:
        if self.game.game_over:
            self.game.reset()
            self.refresh()
            return
        try:
            self.game.start_round(self.bet_var.get())
        except (ValueError, tk.TclError) as e:
            messagebox.showwarning("Invalid bet", str(e))
            return
        self.refresh()
        self._maybe_run_dealer()

    def hit(self) -> None:
        self.game.hit()
        self.refresh()
        self._maybe_run_dealer()

    def stand(self) -> None:
        self.game.stand()
        self.refresh()
        self._maybe_run_dealer()

    def double_down(self) -> None:
        self.game.double_down()
        self.refresh()
        self._maybe_run_dealer()

    def split(self) -> None:
        self.game.split()
        self.refresh()

    def _maybe_run_dealer(self) -> None:
        if self.game.phase == DEALER_TURN:
            self.root.after(DEALER_DELAY_MS, self._dealer_tick)

    def _dealer_tick(self) -> None:
        if self.game.phase != DEALER_TURN:
            return
        drew = self.game.dealer_step()
        self.refresh()
        if drew:
            self.root.after(DEALER_DELAY_MS, self._dealer_tick)

    # ----- drawing -----
    def refresh(self) -> None:
        g = self.game
        save_data(self.save_path, g.balance, g.stats)
        self.balance_var.set(f"Balance: {g.balance}")
        self.status_var.set(g.message)
        self._draw_table()

        in_play = g.phase == PLAYER_TURN
        self.hit_btn.config(state="normal" if in_play else "disabled")
        self.stand_btn.config(state="normal" if in_play else "disabled")
        self.double_btn.config(state="normal" if g.can_double_down else "disabled")
        self.split_btn.config(state="normal" if g.can_split else "disabled")
        can_deal = g.phase in (BETTING, ROUND_OVER)
        self.deal_btn.config(state="normal" if can_deal else "disabled",
                             text="New game" if g.game_over else "Deal")
        self.bet_spin.config(state="normal" if can_deal else "disabled")

    def _draw_table(self) -> None:
        g = self.game
        c = self.canvas
        c.delete("all")
        hide_hole = g.phase == PLAYER_TURN

        c.create_text(10, 8, anchor="nw", fill="white",
                      font=("Helvetica", 12, "bold"),
                      text=self._label("Dealer", g.dealer, hide_hole))
        for i, card in enumerate(g.dealer):
            self._draw_card(10 + i * (CARD_W + 10), 32, card,
                            face_down=(hide_hole and i == 1))

        for hidx, hand in enumerate(g.hands):
            xbase = 10 + hidx * 280
            active = len(g.hands) > 1 and g.phase == PLAYER_TURN and hidx == g.active_hand
            c.create_text(xbase, 166, anchor="nw", fill="#ffe066" if active else "white",
                          font=("Helvetica", 12, "bold"),
                          text=self._label(f"Hand {hidx + 1}" if len(g.hands) > 1 else "You", hand, False))
            for i, card in enumerate(hand):
                self._draw_card(xbase + i * (CARD_W + 10), 190, card)

    @staticmethod
    def _label(name: str, hand: list, hide_hole: bool) -> str:
        if not hand:
            return name
        if hide_hole:
            return f"{name}: ?"
        return f"{name}: {hand_value(hand)}"

    def _draw_card(self, x: int, y: int, card: Any, face_down: bool = False) -> None:
        c = self.canvas
        if face_down:
            c.create_rectangle(x, y, x + CARD_W, y + CARD_H, fill="#1d3a8a",
                               outline="white", width=2)
            c.create_rectangle(x + 8, y + 8, x + CARD_W - 8, y + CARD_H - 8,
                               outline="#9db4ff")
            return
        color = "#c0392b" if card.is_red else "#111111"
        c.create_rectangle(x, y, x + CARD_W, y + CARD_H, fill="white",
                           outline="#333", width=2)
        c.create_text(x + 8, y + 8, anchor="nw", fill=color,
                      font=("Helvetica", 14, "bold"), text=card.rank)
        c.create_text(x + CARD_W / 2, y + CARD_H / 2, fill=color,
                      font=("Helvetica", 30), text=card.suit)


def run() -> None:
    """Launch the Blackjack application."""
    root = tk.Tk()
    BlackjackApp(root)
    root.mainloop()
