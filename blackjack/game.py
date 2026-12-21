"""Blackjack game logic. No UI code here, so it is easy to test and reuse."""
import random
import json
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

SUITS = ["♠", "♥", "♦", "♣"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]

BETTING, PLAYER_TURN, DEALER_TURN, ROUND_OVER = "betting", "player", "dealer", "over"


@dataclass(frozen=True)
class Card:
    """A standard playing card."""
    rank: str
    suit: str

    @property
    def is_red(self) -> bool:
        """Return whether the card has a red suit."""
        return self.suit in ("♥", "♦")

    def __str__(self) -> str:
        """Return the compact rank and suit label."""
        return f"{self.rank}{self.suit}"


class Deck:
    """Shuffled multi-deck shoe."""
    def __init__(self, rng: Optional[random.Random] = None, decks: int = 6) -> None:
        """Create and shuffle a shoe containing the requested decks."""
        self._rng = rng or random.Random()
        self.decks = decks
        self._refill()

    def _refill(self) -> None:
        self.cards = [Card(r, s) for _ in range(self.decks) for s in SUITS for r in RANKS]
        self._rng.shuffle(self.cards)

    def draw(self) -> Card:
        """Draw one card, refilling an empty shoe if needed."""
        if not self.cards:
            self._refill()
        return self.cards.pop()

    def maybe_reshuffle(self) -> None:
        """Reshuffle when fewer than one quarter of the shoe remains."""
        if len(self.cards) < self.decks * 52 * 0.25:
            self._refill()


DEFAULT_STATS = {"hands_played": 0, "wins": 0, "losses": 0,
                 "pushes": 0, "biggest_win": 0}


def load_save(path: str, default_balance: int = 100) -> Tuple[int, Dict[str, int]]:
    """Load persisted balance and stats, falling back safely on invalid data."""
    try:
        with open(path, "r", encoding="utf-8") as stream:
            data = json.load(stream)
        stats = dict(DEFAULT_STATS)
        stats.update({key: int(value) for key, value in data["stats"].items()
                      if key in stats and isinstance(value, (int, float))})
        balance = int(data["balance"])
        if balance < 0:
            raise ValueError("negative balance")
        return balance, stats
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return default_balance, dict(DEFAULT_STATS)


def save_data(path: str, balance: int, stats: Dict[str, int]) -> None:
    """Save balance and statistics as JSON."""
    with open(path, "w", encoding="utf-8") as stream:
        json.dump({"balance": balance, "stats": stats}, stream, indent=2)


# ---------- Rule engine ----------
def hand_value(hand: List[Card]) -> int:
    """Total a hand. Aces count as 11, dropping to 1 to avoid busting."""
    total, aces = 0, 0
    for card in hand:
        if card.rank in ("J", "Q", "K"):
            total += 10
        elif card.rank == "A":
            total += 11
            aces += 1
        else:
            total += int(card.rank)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def is_blackjack(hand: List[Card]) -> bool:
    """Return whether a two-card hand totals 21."""
    return len(hand) == 2 and hand_value(hand) == 21


def dealer_should_hit(hand: List[Card]) -> bool:
    """Dealer AI: hit on 16 or less, stand on 17 or more."""
    return hand_value(hand) < 17


def recommend_move(player_hand: List[Card], dealer_upcard: Card,
                   can_double: bool, can_split: bool) -> str:
    """Return a practical basic-strategy move for a multi-deck game."""
    up = 11 if dealer_upcard.rank == "A" else (10 if dealer_upcard.rank in ("10", "J", "Q", "K") else int(dealer_upcard.rank))
    total = hand_value(player_hand)
    if can_split and len(player_hand) == 2 and player_hand[0].rank == player_hand[1].rank:
        pair = player_hand[0].rank
        if pair in ("A", "8") or (pair == "9" and up not in (7, 10, 11)) or (pair == "7" and up <= 7) or (pair == "6" and up <= 6) or (pair == "4" and up in (5, 6)) or (pair == "2" and up <= 7) or (pair == "3" and up <= 7):
            return "split"
    soft = any(card.rank == "A" for card in player_hand) and total <= 21
    if soft and len(player_hand) > 1:
        hard_total = total - 10
        if hard_total in (13, 14) and up in (5, 6) and can_double: return "double"
        if hard_total in (15, 16) and up in (4, 5, 6) and can_double: return "double"
        if hard_total == 17 and up in (3, 4, 5, 6) and can_double: return "double"
        if total == 18 and up in (3, 4, 5, 6) and can_double: return "double"
        return "stand" if total >= 19 or (total == 18 and up <= 8) else "hit"
    if total >= 17: return "stand"
    if 13 <= total <= 16: return "stand" if 2 <= up <= 6 else "hit"
    if total == 12: return "stand" if 4 <= up <= 6 else "hit"
    if can_double and ((total == 11) or (total == 10 and up <= 9) or (total == 9 and 3 <= up <= 6)):
        return "double"
    return "hit"


# ---------- Game state / turn logic ----------
class Game:
    """Manage blackjack state, turns, wagers, and results."""
    def __init__(self, balance: int = 100, rng: Optional[random.Random] = None,
                 stats: Optional[Dict[str, int]] = None) -> None:
        """Start a game with a balance and optional saved statistics."""
        self.start_balance = balance
        self.balance = balance
        self.deck = Deck(rng)
        self.stats = dict(DEFAULT_STATS)
        if stats:
            self.stats.update(stats)
        self.player = []
        self.hands = [self.player]
        self.bets = [0]
        self.active_hand = 0
        self.split_aces = False
        self.dealer = []
        self.bet = 0
        self.phase = BETTING
        self.message = "Place your bet."

    @property
    def game_over(self) -> bool:
        return self.phase in (BETTING, ROUND_OVER) and self.balance <= 0

    def reset(self) -> None:
        """Reset to the starting balance."""
        self.__init__(self.start_balance)

    def start_round(self, bet: int) -> None:
        """Deal a round using the requested wager."""
        if self.phase not in (BETTING, ROUND_OVER):
            raise ValueError("Round already in progress.")
        if not 1 <= bet <= self.balance:
            raise ValueError(f"Bet must be between 1 and {self.balance}.")
        self.deck.maybe_reshuffle()
        self.bet = bet
        self.player = [self.deck.draw(), self.deck.draw()]
        self.hands = [self.player]
        self.bets = [bet]
        self.active_hand = 0
        self.split_aces = False
        self.dealer = [self.deck.draw(), self.deck.draw()]
        self.phase = PLAYER_TURN
        self.message = "Hit or stand?"
        if is_blackjack(self.player) or is_blackjack(self.dealer):
            self._settle()

    def hit(self) -> None:
        """Draw a card for the active player hand."""
        self._require(PLAYER_TURN)
        current = self.player if len(self.hands) == 1 else self.hands[self.active_hand]
        current.append(self.deck.draw())
        if hand_value(current) > 21 and len(self.hands) == 1:
            self._settle()
        elif hand_value(current) > 21 or hand_value(current) == 21 or self.split_aces:
            self._finish_hand()

    def stand(self) -> None:
        """Finish the active hand's decisions."""
        self._require(PLAYER_TURN)
        self._finish_hand()

    @property
    def can_split(self) -> bool:
        return (self.phase == PLAYER_TURN and len(self.hands) == 1
                and len(self.player) == 2 and self.player[0].rank == self.player[1].rank
                and self.balance >= 2 * self.bet)

    def split(self) -> None:
        """Split a matching opening pair into two hands."""
        self._require(PLAYER_TURN)
        if not self.can_split:
            raise ValueError("Split requires a matching pair and enough balance.")
        first, second = self.player
        self.hands = [[first, self.deck.draw()], [second, self.deck.draw()]]
        self.player = self.hands[0]
        self.bets = [self.bet, self.bet]
        self.active_hand = 0
        self.split_aces = first.rank == "A"
        self.message = "Playing hand 1 of 2."
        if self.split_aces:
            self._finish_hand()
            self._finish_hand()

    def _finish_hand(self) -> None:
        if hand_value(self.player) > 21 and len(self.hands) == 1:
            self._settle()
            return
        if self.active_hand + 1 < len(self.hands):
            self.active_hand += 1
            self.player = self.hands[self.active_hand]
            self.message = "Playing hand 2 of 2."
        else:
            self.phase = DEALER_TURN
            self.message = "Dealer's turn..."

    @property
    def can_double_down(self) -> bool:
        """Whether the player can double on their first decision."""
        return (self.phase == PLAYER_TURN and len(self.player) == 2
                and self.balance >= 2 * self.bet)

    def double_down(self) -> None:
        """Double the wager, draw one card, and pass play to the dealer."""
        self._require(PLAYER_TURN)
        if len(self.player) != 2:
            raise ValueError("Double down is only allowed on the first decision.")
        if self.balance < 2 * self.bet:
            raise ValueError("Insufficient balance to double the bet.")
        self.bet *= 2
        self.player.append(self.deck.draw())
        if hand_value(self.player) > 21:
            self._settle()
        else:
            self.stand()

    def dealer_step(self) -> bool:
        """Dealer draws one card if needed. Returns True if a card was drawn."""
        self._require(DEALER_TURN)
        if dealer_should_hit(self.dealer):
            self.dealer.append(self.deck.draw())
            return True
        self._settle()
        return False

    def play_dealer(self) -> None:
        """Play dealer draws through settlement."""
        while self.phase == DEALER_TURN:
            self.dealer_step()

    def _require(self, phase: str) -> None:
        if self.phase != phase:
            raise ValueError(f"Not allowed during '{self.phase}' phase.")

    def _settle(self) -> None:
        if self.phase == ROUND_OVER:
            return
        if len(self.hands) == 1:
            self.hands[0] = self.player
        if len(self.hands) > 1:
            for cards, wager in zip(self.hands, self.bets):
                self._settle_hand(cards, wager, count=False)
            self.stats["hands_played"] += 2
            self.phase = ROUND_OVER
            return
        self._settle_hand(self.player, self.bet, count=True)
        self.phase = ROUND_OVER
        if self.balance <= 0:
            self.message += " You're out of money!"

    def _settle_hand(self, player: List[Card], wager: int, count: bool = True) -> None:
        p, d = hand_value(player), hand_value(self.dealer)
        before = self.balance
        result = "push"
        if p > 21:
            self.balance -= wager
            self.message = "Bust! You lose."
            result = "loss"
        elif len(self.hands) == 1 and is_blackjack(player) and is_blackjack(self.dealer):
            self.message = "Both have Blackjack. Push."
        elif len(self.hands) == 1 and is_blackjack(player):
            self.balance += int(wager * 1.5)
            self.message = "Blackjack! You win 1.5x."
            result = "win"
        elif is_blackjack(self.dealer):
            self.balance -= wager
            self.message = "Dealer has Blackjack. You lose."
            result = "loss"
        elif d > 21 or p > d:
            self.balance += wager
            self.message = "You win!"
            result = "win"
        elif p < d:
            self.balance -= wager
            self.message = "Dealer wins."
            result = "loss"
        else:
            self.message = "Push (tie)."
        if count:
            self.stats["hands_played"] += 1
        self.stats["wins" if result == "win" else "losses" if result == "loss" else "pushes"] += 1
        if result == "win":
            self.stats["biggest_win"] = max(self.stats["biggest_win"], self.balance - before)
