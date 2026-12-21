"""Pure presentation helpers for Blackjack UI text."""
from typing import List

from .game import Card, DEALER_TURN, PLAYER_TURN, ROUND_OVER, hand_value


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


def status_message(phase: str, balance_change: int = 0, message: str = "") -> str:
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
    return "Step 1: Choose your bet, then press Deal"
