"""Blackjack game logic. No UI code here, so it is easy to test and reuse."""
import random
from dataclasses import dataclass

SUITS = ["♠", "♥", "♦", "♣"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]

BETTING, PLAYER_TURN, DEALER_TURN, ROUND_OVER = "betting", "player", "dealer", "over"


@dataclass(frozen=True)
class Card:
    rank: str
    suit: str

    @property
    def is_red(self):
        return self.suit in ("♥", "♦")

    def __str__(self):
        return f"{self.rank}{self.suit}"


class Deck:
    def __init__(self, rng=None):
        self._rng = rng or random.Random()
        self._refill()

    def _refill(self):
        self.cards = [Card(r, s) for s in SUITS for r in RANKS]
        self._rng.shuffle(self.cards)

    def draw(self):
        if not self.cards:
            self._refill()
        return self.cards.pop()


# ---------- Rule engine ----------
def hand_value(hand):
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


def is_blackjack(hand):
    return len(hand) == 2 and hand_value(hand) == 21


def dealer_should_hit(hand):
    """Dealer AI: hit on 16 or less, stand on 17 or more."""
    return hand_value(hand) < 17


# ---------- Game state / turn logic ----------
class Game:
    def __init__(self, balance=100, rng=None):
        self.start_balance = balance
        self.balance = balance
        self.deck = Deck(rng)
        self.player = []
        self.dealer = []
        self.bet = 0
        self.phase = BETTING
        self.message = "Place your bet."

    @property
    def game_over(self):
        return self.phase in (BETTING, ROUND_OVER) and self.balance <= 0

    def reset(self):
        self.__init__(self.start_balance)

    def start_round(self, bet):
        if self.phase not in (BETTING, ROUND_OVER):
            raise ValueError("Round already in progress.")
        if not 1 <= bet <= self.balance:
            raise ValueError(f"Bet must be between 1 and {self.balance}.")
        self.bet = bet
        self.player = [self.deck.draw(), self.deck.draw()]
        self.dealer = [self.deck.draw(), self.deck.draw()]
        self.phase = PLAYER_TURN
        self.message = "Hit or stand?"
        if is_blackjack(self.player) or is_blackjack(self.dealer):
            self._settle()

    def hit(self):
        self._require(PLAYER_TURN)
        self.player.append(self.deck.draw())
        if hand_value(self.player) > 21:
            self._settle()
        elif hand_value(self.player) == 21:
            self.stand()

    def stand(self):
        self._require(PLAYER_TURN)
        self.phase = DEALER_TURN
        self.message = "Dealer's turn..."

    @property
    def can_double_down(self):
        """Whether the player can double on their first decision."""
        return (self.phase == PLAYER_TURN and len(self.player) == 2
                and self.balance >= 2 * self.bet)

    def double_down(self):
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

    def dealer_step(self):
        """Dealer draws one card if needed. Returns True if a card was drawn."""
        self._require(DEALER_TURN)
        if dealer_should_hit(self.dealer):
            self.dealer.append(self.deck.draw())
            return True
        self._settle()
        return False

    def play_dealer(self):
        while self.phase == DEALER_TURN:
            self.dealer_step()

    def _require(self, phase):
        if self.phase != phase:
            raise ValueError(f"Not allowed during '{self.phase}' phase.")

    def _settle(self):
        p, d = hand_value(self.player), hand_value(self.dealer)
        if is_blackjack(self.player) and is_blackjack(self.dealer):
            self.message = "Both have Blackjack. Push."
        elif is_blackjack(self.player):
            self.balance += int(self.bet * 1.5)
            self.message = "Blackjack! You win 1.5x."
        elif is_blackjack(self.dealer):
            self.balance -= self.bet
            self.message = "Dealer has Blackjack. You lose."
        elif p > 21:
            self.balance -= self.bet
            self.message = "Bust! You lose."
        elif d > 21 or p > d:
            self.balance += self.bet
            self.message = "You win!"
        elif p < d:
            self.balance -= self.bet
            self.message = "Dealer wins."
        else:
            self.message = "Push (tie)."
        self.phase = ROUND_OVER
        if self.balance <= 0:
            self.message += " You're out of money!"
