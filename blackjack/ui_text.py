"""Pure presentation helpers for Blackjack UI text."""
from typing import List

from .game import BETTING, Card, DEALER_TURN, PLAYER_TURN, ROUND_OVER, hand_value


def clamp_bet(current_bet: int, chip_value: int, balance: int) -> int:
    """Add a chip to a bet while limiting it to the available balance."""
    return min(max(0, current_bet + chip_value), max(0, balance))


def can_deal(phase: str, valid_bet: bool, game_over: bool) -> bool:
    """Return whether Deal or New game can be pressed in the current phase."""
    return phase not in (PLAYER_TURN, DEALER_TURN) and (valid_bet or game_over)


def hand_total_label(cards: List[Card]) -> str:
    """Format a hand total, including soft 17 and bust states."""
    total = hand_value(cards)
    if total > 21:
        return f"{total} · BUST"
    low_total = sum(1 if card.rank == "A" else
                    10 if card.rank in ("J", "Q", "K") else int(card.rank)
                    for card in cards)
    soft = any(card.rank == "A" for card in cards) and low_total + 10 == total
    return f"{total} · Soft 17" if soft and total == 17 else f"{total}"


def status_message(phase: str, balance_change: int = 0, message: str = "",
                   bet: int = 0, balance: int = 0) -> str:
    """Build a clear next-action prompt from the game phase and outcome."""
    if phase == PLAYER_TURN:
        return "Your turn: Hit to take a card, Stand to hold"
    if phase == DEALER_TURN:
        return "Dealer is playing..."
    if phase == ROUND_OVER:
        lower = message.lower()
        if "blackjack" in lower:
            result = "Blackjack!"
        elif "push" in lower or "tie" in lower:
            result = "Push."
        elif "win" in lower:
            result = f"You win {abs(balance_change)}!"
        elif "lose" in lower or "bust" in lower:
            result = f"You lose {abs(balance_change)}."
        else:
            result = message or "Round complete."
        return f"{result} Press Deal for a new round."
    if bet <= 0:
        return "Step 1: Pick your chips, then press the DEAL button · Add a chip to your bet first"
    if bet > balance:
        return f"Bet can't exceed your balance ({balance})"
    return "Step 1: Pick your chips, then press the DEAL button"
