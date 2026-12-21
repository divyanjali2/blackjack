# Blackjack

[![Tests](https://github.com/<your-username>/blackjack-game/actions/workflows/tests.yml/badge.svg)](https://github.com/<your-username>/blackjack-game/actions/workflows/tests.yml)

A desktop Blackjack game built with Python and Tkinter. It uses only the Python standard library.

## Features

- Blackjack rules with Aces valued as 1 or 11 and natural Blackjack paying 3:2
- Six deck shoe, reshuffled when fewer than 25% of its cards remain
- Hit, stand, double down, and split, including one card per split Ace
- Basic strategy hints
- Persistent balance and statistics (hands played, wins, losses, pushes, biggest win)
- Hidden dealer hole card and animated dealer turns

## Controls

- **Deal** starts a round; choose a wager with the spinbox or quick bet buttons **5**, **10**, and **25**.
- **Hit**, **Stand**, **Double**, and **Split** act on the current hand when allowed.
- **Hint** displays a recommended move. **Stats** shows your record. **Rules** explains payouts.
- Keyboard shortcuts: **H** hit, **S** stand, **D** double, **P** split, **Enter** deal.

## Run the game

Requires Python 3.9 or newer with Tkinter available.

```bash
python main.py
```

Balance and statistics are saved to `stats.json` in the project folder.

## Run tests

```bash
python -m unittest discover tests
```

## Screenshot

Screenshot: _placeholder_

## UI

Use the chip buttons to add 5, 10, 25, or 100 to your bet, then select **Deal**. **Clear Bet** resets the uncommitted wager. During play, use **Hit**, **Stand**, **Double**, or **Split** when enabled. **Hint**, **Stats**, and **Rules** are available in the top bar.

Keyboard shortcuts: **H** hit, **S** stand, **Enter** or **Space** deal, and **C** clear the bet.

Screenshot: _placeholder_

## How to play

On first launch, follow the welcome guide or press **?** or **F1** to reopen it. Choose a wager with the chips and press **Deal**. Your goal is to get closer to 21 than the dealer without busting. **Hit** takes a card, **Stand** holds, **Double** doubles the wager for one card, and **Split** separates a matching pair into two hands. Blackjack pays 3:2, a normal win pays 1:1, a push returns the bet, and the dealer hits until 17.
