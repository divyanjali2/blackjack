import random
import unittest

from blackjack.game import (BETTING, PLAYER_TURN, ROUND_OVER, Card, Game,
                            dealer_should_hit, hand_value, is_blackjack)


def hand(*ranks):
    return [Card(r, "♠") for r in ranks]


class HandValueTests(unittest.TestCase):
    def test_face_cards_are_ten(self):
        self.assertEqual(hand_value(hand("K", "Q")), 20)

    def test_ace_counts_as_eleven_when_safe(self):
        self.assertEqual(hand_value(hand("A", "6")), 17)

    def test_ace_drops_to_one_to_avoid_bust(self):
        self.assertEqual(hand_value(hand("A", "9", "5")), 15)

    def test_multiple_aces(self):
        self.assertEqual(hand_value(hand("A", "A", "9")), 21)

    def test_blackjack_detection(self):
        self.assertTrue(is_blackjack(hand("A", "K")))
        self.assertFalse(is_blackjack(hand("7", "7", "7")))


class DealerAITests(unittest.TestCase):
    def test_hits_below_17(self):
        self.assertTrue(dealer_should_hit(hand("10", "6")))

    def test_stands_on_17(self):
        self.assertFalse(dealer_should_hit(hand("10", "7")))


class GameFlowTests(unittest.TestCase):
    def make_game(self, seed=1):
        return Game(balance=100, rng=random.Random(seed))

    def test_invalid_bet_rejected(self):
        g = self.make_game()
        with self.assertRaises(ValueError):
            g.start_round(0)
        with self.assertRaises(ValueError):
            g.start_round(101)

    def test_cannot_hit_before_round_starts(self):
        g = self.make_game()
        self.assertEqual(g.phase, BETTING)
        with self.assertRaises(ValueError):
            g.hit()

    def test_round_always_finishes_and_balance_stays_sane(self):
        for seed in range(200):
            g = self.make_game(seed)
            g.start_round(10)
            if g.phase == PLAYER_TURN:
                g.stand()
                g.play_dealer()
            self.assertEqual(g.phase, ROUND_OVER)
            self.assertIn(g.balance, (85, 90, 100, 110, 115))

    def test_bust_loses_bet(self):
        g = self.make_game()
        g.start_round(10)
        g.phase = PLAYER_TURN
        g.player = hand("10", "9")
        g.dealer = hand("10", "7")
        g.balance = 100
        g.deck.cards.append(Card("5", "♥"))
        g.hit()
        self.assertEqual(g.phase, ROUND_OVER)
        self.assertEqual(g.balance, 90)


if __name__ == "__main__":
    unittest.main()
