import random
import tempfile
import unittest
from pathlib import Path

from blackjack.game import (BETTING, PLAYER_TURN, ROUND_OVER, Card, Game,
                            Deck, dealer_should_hit, hand_value, is_blackjack,
                            load_save, save_data, recommend_move)
from blackjack.ui_text import can_deal, clamp_bet, hand_total_label, status_message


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


class DoubleDownTests(unittest.TestCase):
    def setup_play(self, player, dealer, balance=100, bet=10, draw="2"):
        g = Game(balance=balance, rng=random.Random(1))
        g.phase = PLAYER_TURN
        g.player, g.dealer, g.bet = hand(*player), hand(*dealer), bet
        g.deck.cards.append(Card(draw, "♠"))
        return g

    def test_double_down_allowed_and_deals_one_then_dealer_plays(self):
        g = self.setup_play(("10", "5"), ("10", "7"))
        before = len(g.deck.cards)
        self.assertTrue(g.can_double_down)
        g.double_down()
        self.assertEqual(g.bet, 20)
        self.assertEqual(len(g.player), 3)
        self.assertEqual(len(g.deck.cards), before - 1)
        self.assertEqual(g.phase, "dealer")
        g.play_dealer()
        self.assertEqual(g.phase, ROUND_OVER)

    def test_disallowed_after_hit_or_with_insufficient_balance(self):
        g = self.setup_play(("10", "5", "2"), ("10", "7"))
        self.assertFalse(g.can_double_down)
        with self.assertRaises(ValueError):
            g.double_down()
        g = self.setup_play(("10", "5"), ("10", "7"), balance=19)
        self.assertFalse(g.can_double_down)
        with self.assertRaises(ValueError):
            g.double_down()

    def test_bust_after_doubling_loses_doubled_bet(self):
        g = self.setup_play(("10", "9"), ("10", "7"), draw="5")
        g.double_down()
        self.assertEqual(g.balance, 80)
        self.assertEqual(g.phase, ROUND_OVER)

    def test_win_and_loss_use_doubled_bet(self):
        win = self.setup_play(("10", "5"), ("10", "7"), draw="6")
        win.double_down()
        win.play_dealer()
        self.assertEqual(win.balance, 120)
        loss = self.setup_play(("8", "3"), ("10", "10"), draw="6")
        loss.double_down()
        loss.play_dealer()
        self.assertEqual(loss.balance, 80)


class SplitTests(unittest.TestCase):
    def setup_pair(self, rank="8", balance=100, dealer=("10", "7")):
        g = Game(balance=balance, rng=random.Random(3))
        g.phase = PLAYER_TURN
        g.player = hand(rank, rank)
        g.dealer = hand(*dealer)
        g.bet = 10
        g.deck.cards.extend([Card("3", "♠"), Card("K", "♠")])
        return g

    def test_split_plays_both_hands_then_dealer_once_and_settles_separately(self):
        g = self.setup_pair()
        self.assertTrue(g.can_split)
        g.split()
        self.assertEqual([len(h) for h in g.hands], [2, 2])
        self.assertEqual(g.bets, [10, 10])
        g.stand()
        self.assertEqual(g.active_hand, 1)
        g.stand()
        self.assertEqual(g.phase, "dealer")
        g.play_dealer()
        self.assertEqual(g.phase, ROUND_OVER)
        self.assertEqual(g.balance, 100)  # first hand loses, second wins

    def test_rejects_nonpair_and_insufficient_balance(self):
        g = self.setup_pair(balance=19)
        self.assertFalse(g.can_split)
        with self.assertRaises(ValueError):
            g.split()
        g = self.setup_pair()
        g.player = hand("8", "9")
        self.assertFalse(g.can_split)

    def test_split_aces_receive_one_card_each_and_21_pays_even_money(self):
        g = self.setup_pair("A", dealer=("10", "7"))
        g.deck.cards.extend([Card("K", "♠"), Card("Q", "♠")])
        g.split()
        self.assertEqual([len(h) for h in g.hands], [2, 2])
        self.assertEqual(g.active_hand, 1)
        self.assertEqual(g.phase, "dealer")
        g.play_dealer()
        self.assertEqual(g.balance, 120)


class ShoeAndStatsTests(unittest.TestCase):
    def test_shoe_has_six_decks_and_reshuffles_below_quarter(self):
        deck = Deck(random.Random(1))
        self.assertEqual(len(deck.cards), 312)
        deck.cards = deck.cards[:77]
        deck.maybe_reshuffle()
        self.assertEqual(len(deck.cards), 312)
        deck.cards = deck.cards[:78]
        deck.maybe_reshuffle()
        self.assertEqual(len(deck.cards), 78)

    def test_load_missing_corrupt_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stats.json"
            self.assertEqual(load_save(path), (100, {"hands_played": 0, "wins": 0,
                             "losses": 0, "pushes": 0, "biggest_win": 0}))
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(load_save(path)[0], 100)
            stats = {"hands_played": 2, "wins": 1, "losses": 1,
                     "pushes": 0, "biggest_win": 10}
            save_data(path, 110, stats)
            self.assertEqual(load_save(path), (110, stats))

    def test_stats_count_hand_result(self):
        g = Game(balance=100, rng=random.Random(1))
        g.phase = PLAYER_TURN
        g.player, g.dealer, g.bet = hand("10", "9"), hand("10", "Q"), 10
        g._settle()
        self.assertEqual(g.stats["hands_played"], 1)
        self.assertEqual(g.stats["losses"], 1)


class StrategyTests(unittest.TestCase):
    def test_well_known_basic_strategy_cases(self):
        cases = [
            (("8", "8"), "6", True, True, "split"),
            (("A", "A"), "10", True, True, "split"),
            (("10", "10"), "6", True, True, "stand"),
            (("10", "6"), "10", True, False, "hit"),
            (("10", "6"), "5", True, False, "stand"),
            (("5", "6"), "9", True, False, "double"),
            (("5", "5"), "10", True, False, "hit"),
            (("A", "7"), "6", True, False, "double"),
            (("A", "7"), "9", False, False, "hit"),
            (("10", "7"), "A", False, False, "stand"),
        ]
        for player, dealer, can_double, can_split, expected in cases:
            with self.subTest(player=player, dealer=dealer):
                self.assertEqual(recommend_move(hand(*player), hand(dealer)[0],
                                 can_double, can_split), expected)


class UiTextTests(unittest.TestCase):
    def test_hand_total_labels_soft_and_bust(self):
        self.assertEqual(hand_total_label(hand("A", "6")), "17 · Soft 17")
        self.assertEqual(hand_total_label(hand("K", "Q", "5")), "25 · BUST")

    def test_status_prompts_and_outcomes(self):
        self.assertIn("Pick your chips", status_message(BETTING))
        self.assertIn("Your turn", status_message(PLAYER_TURN))
        self.assertEqual(status_message("dealer"), "Dealer is playing...")
        self.assertIn("win 20", status_message(ROUND_OVER, 20, "You win!"))

    def test_bet_clamps_at_balance(self):
        self.assertEqual(clamp_bet(10, 10, 15), 15)
        self.assertEqual(clamp_bet(0, 5, 3), 3)

    def test_zero_bet_disables_deal_and_phase_messages_are_clear(self):
        self.assertIn("Add a chip", status_message(BETTING, bet=0, balance=15))
        self.assertIn("DEAL button", status_message(BETTING, bet=5, balance=15))
        self.assertEqual(status_message("dealer", bet=5, balance=15), "Dealer is playing...")
        self.assertIn("Press Deal", status_message(ROUND_OVER, 5, "You win!", 5, 15))

    def test_deal_enabled_only_for_valid_wager_or_game_over(self):
        self.assertFalse(can_deal(BETTING, False, False))
        self.assertTrue(can_deal(BETTING, True, False))
        self.assertTrue(can_deal(ROUND_OVER, False, True))
        self.assertFalse(can_deal(PLAYER_TURN, True, False))


if __name__ == "__main__":
    unittest.main()
