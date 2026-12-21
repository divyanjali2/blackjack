# Blackjack

A desktop Blackjack game in Python with a Tkinter UI. Play against a dealer AI, place bets and try to grow your balance.

## Features
- Full Blackjack rules: Aces as 1 or 11, Blackjack pays 1.5x, dealer hits until 17
- In-game Rules button with a quick guide to card values and payouts
- Betting system with a starting balance of 100
- Animated dealer turn and hidden hole card
- Game logic separated from the UI, with unit tests
- No external dependencies

## Run it
Requires Python 3.9+ (Tkinter comes bundled with most installs).

```bash
git clone https://github.com/<your-username>/blackjack-game.git
cd blackjack-game
python main.py
```

## Run the tests
```bash
python -m unittest discover tests
```

## Project structure
```
blackjack/
  game.py    # rules, deck, dealer AI, turn logic (no UI)
  gui.py     # Tkinter interface
main.py      # entry point
tests/       # unit tests
```

## Ideas for next versions
- Double down and split
- Smarter AI opponents using basic strategy
- Card images and sound with Pygame
- Uno mode reusing the same game architecture
