# Heads-Up Multiplayer Poker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Play a real hand of No-Limit Hold'em, heads-up, across two terminal clients connected to a local server, as a playground for a future CFR regret-minimization agent.

**Architecture:** Extend `Table`/`Player` in place with a synchronous, non-blocking betting engine (no networking, no I/O) reused by a thread-per-connection TCP server speaking a JSON-lines protocol. The equity simulator (`poker.py`, `simulator.py`, `equity_calculator.py`) stays fully untouched via a backward-compatible `Table.hands` property.

**Tech Stack:** Python 3, stdlib only (`socket`, `threading`, `json`, `argparse`), pytest.

**Spec:** `docs/superpowers/specs/2026-07-03-poker-headsup-multiplayer-design.md`

## Global Constraints

- Heads-up (exactly 2 players) only — do not generalize turn-order/pot logic to N players.
- `src/poker.py`, `src/simulator.py`, `src/equity_calculator.py`, and `test/test_equity_calculator.py` must not change at all. Verify by running their tests after every task that touches `src/table.py` or `src/player.py`.
- No side pots — heads-up only needs the uncalled-bet-return rule.
- Account balances may go negative; no buy-in cap.
- Server is the durable owner of hand-history logs and account balances; client only persists its own reconnect token.
- Follow existing test conventions: `TestClassName` classes in `test/test_*.py`, flat imports (`from card import Card`), no relative package imports — `pytest.ini` currently sets `pythonpath = src` (Task 9 extends this to include `Server`).
- No comments explaining *what* code does; only non-obvious *why* comments, matching the existing codebase's style (mostly comment-free).

---

## Phase A: Betting Engine (`src/player.py`, `src/table.py`)

### Task 1: Fix `evaluator.py`'s incorrect `Hand` import source

`src/evaluator.py` currently does `from table import Hand` (`evaluator.py:6`), which only works because `table.py` incidentally imports `Hand` itself. `Table` (Task 8) needs to import `evaluator` for showdown resolution, which would make this a circular import (`table.py` → `evaluator.py` → `table.py`). `Hand` actually lives in `hand.py`. Fixing the import source now removes the circular-import risk before it's introduced.

**Files:**
- Modify: `src/evaluator.py:6`

**Interfaces:**
- Consumes: nothing new.
- Produces: `evaluator.py` no longer depends on `table.py`, so `table.py` can safely `import evaluator` in Task 8.

- [ ] **Step 1: Confirm nothing depends on `evaluator` re-exporting `Hand`**

Run: `grep -rn "from evaluator import" /home/audie/Poker --include="*.py"`
Expected: only `from evaluator import Ranking` in `src/stats.py`, `src/poker.py`, `src/simulator.py` — no file imports `Hand` from `evaluator`.

- [ ] **Step 2: Fix the import**

In `src/evaluator.py`, change line 6 from:
```python
from table import Hand
```
to:
```python
from hand import Hand
```

- [ ] **Step 3: Run the full existing test suite to confirm nothing broke**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: same pass/fail counts as before this change (this is a no-behavior-change import fix).

- [ ] **Step 4: Commit**

```bash
cd /home/audie/Poker
git add src/evaluator.py
git commit -m "Fix evaluator.py to import Hand from hand.py, not table.py"
```

---

### Task 2: Extend `Player` with per-hand betting state

Add the fields the betting engine needs (`hand`, `folded`, `allIn`, `betThisStreet`, `totalBetThisHand`, `actedThisStreet`) and three small behaviors: resetting for a new hand, resetting for a new street, and committing chips (used for both blinds and actions, capping automatically at the player's stack).

**Files:**
- Modify: `src/player.py` (full rewrite, currently 9 lines)
- Test: `test/test_player.py` (new)

**Interfaces:**
- Produces: `Player(number: int, stackSize: int)` with attributes `number`, `stackSize`, `hand: Hand`, `folded: bool`, `allIn: bool`, `betThisStreet: int`, `totalBetThisHand: int`, `actedThisStreet: bool`; methods `resetForHand() -> None`, `resetForStreet() -> None`, `commitChips(amount: int) -> int`.

- [ ] **Step 1: Write the failing tests**

Create `test/test_player.py`:
```python
from card import Card, ACE, KING, SPADE, HEART
from hand import Hand
from player import Player


class TestPlayer:
    def test_player_creation_defaults(self):
        player = Player(0, 1000)
        assert player.number == 0
        assert player.stackSize == 1000
        assert player.hand == Hand([])
        assert player.folded is False
        assert player.allIn is False
        assert player.betThisStreet == 0
        assert player.totalBetThisHand == 0
        assert player.actedThisStreet is False

    def test_commit_chips_under_stack(self):
        player = Player(0, 1000)
        committed = player.commitChips(100)
        assert committed == 100
        assert player.stackSize == 900
        assert player.betThisStreet == 100
        assert player.totalBetThisHand == 100
        assert player.allIn is False

    def test_commit_chips_accumulates_across_calls(self):
        player = Player(0, 1000)
        player.commitChips(100)
        player.commitChips(50)
        assert player.stackSize == 850
        assert player.betThisStreet == 150
        assert player.totalBetThisHand == 150

    def test_commit_chips_caps_at_stack_and_sets_all_in(self):
        player = Player(0, 300)
        committed = player.commitChips(500)
        assert committed == 300
        assert player.stackSize == 0
        assert player.betThisStreet == 300
        assert player.totalBetThisHand == 300
        assert player.allIn is True

    def test_reset_for_street_keeps_total_but_clears_street_bet(self):
        player = Player(0, 1000)
        player.commitChips(100)
        player.actedThisStreet = True
        player.resetForStreet()
        assert player.betThisStreet == 0
        assert player.totalBetThisHand == 100
        assert player.actedThisStreet is False

    def test_reset_for_hand_clears_everything(self):
        player = Player(0, 1000)
        player.hand.append(Card(ACE, SPADE))
        player.commitChips(100)
        player.folded = True
        player.actedThisStreet = True
        player.resetForHand()
        assert player.hand == Hand([])
        assert player.folded is False
        assert player.allIn is False
        assert player.betThisStreet == 0
        assert player.totalBetThisHand == 0
        assert player.actedThisStreet is False
        assert player.stackSize == 900
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_player.py -v`
Expected: FAIL — `ImportError` or `AttributeError`, `Player` doesn't have these attributes/methods yet.

- [ ] **Step 3: Write the implementation**

Replace `src/player.py` entirely:
```python
from hand import Hand


class Player:
    def __init__(self, number : int, stackSize: int):
        self.number = number
        self.stackSize = stackSize
        self.hand : Hand = Hand([])
        self.folded : bool = False
        self.allIn : bool = False
        self.betThisStreet : int = 0
        self.totalBetThisHand : int = 0
        self.actedThisStreet : bool = False

    def __str__(self):
        return f"P{self.number}: Stack: {self.stackSize}"

    def resetForHand(self):
        self.hand = Hand([])
        self.folded = False
        self.allIn = False
        self.betThisStreet = 0
        self.totalBetThisHand = 0
        self.actedThisStreet = False

    def resetForStreet(self):
        self.betThisStreet = 0
        self.actedThisStreet = False

    def commitChips(self, amount : int) -> int:
        committed = min(amount, self.stackSize)
        self.stackSize -= committed
        self.betThisStreet += committed
        self.totalBetThisHand += committed
        if self.stackSize == 0:
            self.allIn = True
        return committed
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_player.py -v`
Expected: PASS, 6 tests.

- [ ] **Step 5: Commit**

```bash
cd /home/audie/Poker
git add src/player.py test/test_player.py
git commit -m "Extend Player with per-hand betting state"
```

---

### Task 3: `Table.players` becomes the source of truth; `Table.hands` becomes a compat property

Replace the internal `List[Hand]` with `List[Player]`, without changing any externally observable behavior for `equity_calculator.py`/`simulator.py`/`poker.py`. The old `test/ignore_test_table.py` (never collected by pytest — its name doesn't match `test_*.py`) gets superseded by a real `test/test_table.py`; its `Hand`-specific tests already duplicate `test/test_hand.py`.

**Files:**
- Modify: `src/table.py:1-77` (full rewrite of the class body, same file)
- Create: `test/test_table.py`
- Delete: `test/ignore_test_table.py`

**Interfaces:**
- Consumes: `Player` from Task 2 (`resetForHand`, `hand` attribute).
- Produces: `Table(numPlayers=6, buttonPosition=0, hands=[], board=[], startingStack=0, smallBlind=0, bigBlind=0)`; `Table.players: List[Player]`; `Table.hands` (read-only property, `List[Hand]`); existing methods `dealToHands()`, `givePlayerHand(player, hand)`, `commenceRound()`, `simulateRound(hands, board)`, `reset()`, `moveButton()`, `addPlayer()`, `removePlayer()` all still present with identical external behavior.

- [ ] **Step 1: Write the failing tests**

Create `test/test_table.py`:
```python
from card import Card, ACE, KING, QUEEN, JACK, SPADE, HEART, DIAMOND, CLUB
from hand import Hand
from table import Table


class TestTable:
    def test_table_default_size(self):
        table = Table()
        assert len(table) == 6
        assert len(table.players) == 6

    def test_table_custom_size(self):
        table = Table(4)
        assert len(table) == 4
        assert len(table.players) == 4

    def test_table_players_start_with_starting_stack(self):
        table = Table(2, startingStack=10000)
        assert table.players[0].stackSize == 10000
        assert table.players[1].stackSize == 10000

    def test_table_hands_property_reflects_players(self):
        table = Table(2)
        assert table.hands == [Hand([]), Hand([])]
        table.players[0].hand.append(Card(ACE, SPADE))
        assert table.hands[0] == Hand([Card(ACE, SPADE)])

    def test_table_construction_with_hands_kwarg(self):
        hand1 = Hand([Card(ACE, SPADE), Card(KING, SPADE)])
        hand2 = Hand([Card(QUEEN, DIAMOND), Card(JACK, CLUB)])
        table = Table(hands=[hand1, hand2])
        assert len(table) == 2
        assert table.players[0].hand == hand1
        assert table.players[1].hand == hand2
        assert table.hands == [hand1, hand2]
        assert len(table.board.deck) == 48

    def test_table_deal_to_hands(self):
        table = Table()
        table.dealToHands()
        for player in table.players:
            assert len(player.hand) == 2
        assert len(table.players) == 6

    def test_table_reset_clears_hands_not_stacks(self):
        table = Table(2, startingStack=10000)
        table.dealToHands()
        table.players[0].stackSize = 9000
        table.reset()
        for player in table.players:
            assert len(player.hand) == 0
        assert table.players[0].stackSize == 9000

    def test_table_str_uses_hands_property(self):
        table = Table(2)
        assert "P0's Hand" in str(table)
        assert "P1's Hand" in str(table)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: FAIL — `Table` has no `players` attribute yet.

- [ ] **Step 3: Delete the superseded ignore-prefixed test file**

```bash
cd /home/audie/Poker
git rm test/ignore_test_table.py
```

- [ ] **Step 4: Rewrite `src/table.py`**

Replace the full file:
```python
from typing import List

from card import Card
from player import Player
from hand import Hand
from board import Board


class Table():
    def __init__(self, numPlayers : int = 6, buttonPosition : int = 0, hands : List[Hand] = [], board : List[Card] = [],
                 startingStack : int = 0, smallBlind : int = 0, bigBlind : int = 0):
        if hands:
            self.numPlayers = len(hands)
        else:
            self.numPlayers = numPlayers
        self.button = buttonPosition
        self.players : List[Player] = [Player(i, startingStack) for i in range(self.numPlayers)]
        if hands:
            for player, hand in zip(self.players, hands):
                player.hand = hand
        self.board = Board(hands, board)

        self.startingStack = startingStack
        self.smallBlind = smallBlind
        self.bigBlind = bigBlind
        self.handNumber = 0
        self.street = None
        self.currentBet = 0
        self.toAct = None
        self.lastRaiseSize = bigBlind

    def __str__(self):
        playerHands = [f"P{i}'s Hand: {hand}" for i, hand in enumerate(self.hands)]
        return '\n'.join(playerHands + [str(self.board)])

    def __len__(self):
        return self.numPlayers

    @property
    def hands(self) -> List[Hand]:
        return [player.hand for player in self.players]

    def addPlayer(self):
        # TODO: addPlayer
        self.players.append(Player(self.numPlayers, self.startingStack))
        self.numPlayers += 1

    def removePlayer(self):
        # TODO: removePlayer
        self.numPlayers -= 1
        self.players.pop()

    def dealToHands(self):
        curPlayer : int = (self.button + 1) % self.numPlayers
        for _ in range(2*self.numPlayers):
            card : Card = self.board.deck.drawCard()
            self.players[curPlayer].hand.append(card)
            curPlayer = (curPlayer + 1) % self.numPlayers

    def givePlayerHand(self, player : int, hand : Hand):
        if player > len(self.players):
            raise UserWarning("Player does not exist.")
        if self.players[player].hand != Hand([]):
            raise UserWarning("Player already has hand.")
        for card in hand:
            if card not in self.board.deck.drawnCards:
                raise UserWarning("Card not in deck.")
            self.board.deck.drawnCards.remove(card)
        self.players[player].hand = hand

    def commenceRound(self):
        self.dealToHands()

        # wait
        self.board.dealToBoard(3)
        # wait
        self.board.dealToBoard()
        # wait
        self.board.dealToBoard()
        # wait

    def simulateRound(self, hands : List[Hand] = None, board : List[Card] = None):
        for i in range(len(hands)):
            self.givePlayerHand(i, hands[i])

        self.board.board = board

    def reset(self):
        self.board.clearBoard()
        for player in self.players:
            player.hand = Hand([])

    def moveButton(self):
        self.button = (1 + self.button) % self.numPlayers
```

- [ ] **Step 5: Run the new tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: PASS, 8 tests.

- [ ] **Step 6: Run the full suite to confirm the equity simulator is untouched**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All tests pass, including `test/test_equity_calculator.py` (uses `Table(hands=[...], board=...)` and reads `table.hands` — must still pass unmodified).

- [ ] **Step 7: Commit**

```bash
cd /home/audie/Poker
git add src/table.py test/test_table.py test/ignore_test_table.py
git commit -m "Make Table.players the source of truth, keep Table.hands as a compat view"
```

---

### Task 4: `Street` enum and `Table.startNewHand()` — blinds and turn order

Adds a `Street` enum and `startNewHand()`, which moves the button (except on the first hand), resets per-hand player state, reshuffles, deals hole cards, posts blinds, and sets up preflop turn order. Heads-up specific: button posts small blind and acts first preflop; the other seat posts big blind.

**Files:**
- Modify: `src/table.py` (add `Street` enum at module level, add `startNewHand()` method and a private `_postBlinds()` helper)
- Modify: `test/test_table.py` (append tests)

**Interfaces:**
- Consumes: `Player.resetForHand()`, `Player.commitChips()` from Task 2.
- Produces: `Street` enum (`PREFLOP`, `FLOP`, `TURN`, `RIVER`); `Table.startNewHand() -> None`; after calling it, `table.street == Street.PREFLOP`, `table.toAct` is the button seat, `table.currentBet == table.bigBlind`, `table.lastRaiseSize == table.bigBlind`, both players have 2 hole cards, blinds are posted into `betThisStreet`/`totalBetThisHand`/`stackSize`.

- [ ] **Step 1: Update the import line for `Street`**

In `test/test_table.py`, change the top import from:
```python
from table import Table
```
to:
```python
from table import Table, Street
```

- [ ] **Step 2: Write the failing tests**

Append to `test/test_table.py` (add to the `TestTable` class body, same indentation as existing methods):
```python
    def test_start_new_hand_posts_blinds_and_deals(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert len(table.players[0].hand) == 2
        assert len(table.players[1].hand) == 2
        assert table.players[0].stackSize == 9950  # button posts SB
        assert table.players[1].stackSize == 9900  # other seat posts BB
        assert table.players[0].betThisStreet == 50
        assert table.players[1].betThisStreet == 100

    def test_start_new_hand_sets_preflop_turn_order(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.street == Street.PREFLOP
        assert table.toAct == table.button
        assert table.currentBet == 100
        assert table.lastRaiseSize == 100

    def test_start_new_hand_moves_button_on_subsequent_hands(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        firstButton = table.button
        table.startNewHand()
        assert table.button == (firstButton + 1) % 2

    def test_start_new_hand_first_call_does_not_move_button(self):
        table = Table(2, buttonPosition=1, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.button == 1

    def test_start_new_hand_resets_previous_hand_state(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.players[0].folded = True
        table.startNewHand()
        assert table.players[0].folded is False
        assert len(table.players[0].hand) == 2
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: FAIL — `Street` and `startNewHand` don't exist yet.

- [ ] **Step 4: Add the enum and method**

In `src/table.py`, add near the top (after the imports, before `class Table`):
```python
from enum import Enum


class Street(Enum):
    PREFLOP = 0
    FLOP = 1
    TURN = 2
    RIVER = 3
```

Add these methods to `Table` (place after `moveButton`):
```python
    def startNewHand(self):
        if self.handNumber > 0:
            self.moveButton()
        self.handNumber += 1
        self.board.clearBoard()
        for player in self.players:
            player.resetForHand()
        self.street = Street.PREFLOP
        self.lastRaiseSize = self.bigBlind
        self.dealToHands()
        self._postBlinds()

    def _postBlinds(self):
        sbSeat = self.button
        bbSeat = (self.button + 1) % self.numPlayers
        self.players[sbSeat].commitChips(self.smallBlind)
        self.players[bbSeat].commitChips(self.bigBlind)
        self.currentBet = self.bigBlind
        self.toAct = sbSeat
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: PASS, 13 tests.

- [ ] **Step 6: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass.

- [ ] **Step 7: Commit**

```bash
cd /home/audie/Poker
git add src/table.py test/test_table.py
git commit -m "Add Table.startNewHand: blinds, deal, heads-up preflop turn order"
```

---

### Task 5: `legalActions()` and `applyAction()` for fold / check / call

**Files:**
- Modify: `src/table.py` (add `legalActions`, `callAmount`, `minRaiseTo`, `maxRaiseTo`, `applyAction` — raise branch is a stub that raises `NotImplementedError`, filled in Task 6)
- Modify: `test/test_table.py` (append tests)

**Interfaces:**
- Consumes: `Street` and `startNewHand()` from Task 4.
- Produces: `Table.legalActions(seat: int) -> List[str]` (subset of `['fold', 'check', 'call', 'raise']`); `Table.callAmount(seat: int) -> int`; `Table.applyAction(seat: int, action: str, amount: int = None) -> None` — raises `ValueError` on out-of-turn or illegal actions.

- [ ] **Step 1: Write the failing tests**

Append to `test/test_table.py`:
```python
    def test_legal_actions_facing_blind_preflop(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.legalActions(table.button) == ['fold', 'call', 'raise']

    def test_legal_actions_no_bet_to_face(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        bb = (table.button + 1) % 2
        assert 'check' in table.legalActions(bb)
        assert 'call' not in table.legalActions(bb)

    def test_call_amount(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.callAmount(table.button) == 50

    def test_apply_action_out_of_turn_raises(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        bb = (table.button + 1) % 2
        try:
            table.applyAction(bb, 'check')
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_apply_action_illegal_action_raises(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        try:
            table.applyAction(table.button, 'check')
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_apply_action_fold(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'fold')
        assert table.players[table.button].folded is True

    def test_apply_action_call_matches_bet_and_flips_turn(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        assert table.players[button].stackSize == 9900
        assert table.players[button].betThisStreet == 100
        assert table.toAct == bb

    def test_apply_action_check(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        assert table.players[bb].actedThisStreet is True
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: FAIL — `legalActions`/`applyAction`/`callAmount` don't exist yet.

- [ ] **Step 3: Implement**

Add to `Table` (place after `_postBlinds`):
```python
    def callAmount(self, seat : int) -> int:
        return self.currentBet - self.players[seat].betThisStreet

    def minRaiseTo(self, seat : int) -> int:
        player = self.players[seat]
        return min(self.currentBet + self.lastRaiseSize, player.betThisStreet + player.stackSize)

    def maxRaiseTo(self, seat : int) -> int:
        player = self.players[seat]
        return player.betThisStreet + player.stackSize

    def legalActions(self, seat : int) -> List[str]:
        player = self.players[seat]
        opponent = self.players[1 - seat]
        toCall = self.callAmount(seat)
        actions = ['fold']
        if toCall == 0:
            actions.append('check')
        else:
            actions.append('call')
        if not opponent.allIn and player.stackSize > toCall:
            actions.append('raise')
        return actions

    def applyAction(self, seat : int, action : str, amount : int = None):
        if seat != self.toAct:
            raise ValueError(f"It is not seat {seat}'s turn to act.")
        if action not in self.legalActions(seat):
            raise ValueError(f"{action} is not a legal action for seat {seat}.")

        player = self.players[seat]

        if action == 'fold':
            player.folded = True
        elif action == 'check':
            pass
        elif action == 'call':
            player.commitChips(self.callAmount(seat))
        elif action == 'raise':
            raise NotImplementedError("raise is implemented in Task 6")

        player.actedThisStreet = True
        self.toAct = 1 - seat
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: PASS, 21 tests.

- [ ] **Step 5: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass.

- [ ] **Step 6: Commit**

```bash
cd /home/audie/Poker
git add src/table.py test/test_table.py
git commit -m "Add Table.legalActions and applyAction for fold/check/call"
```

---

### Task 6: `applyAction()` raise, min-raise validation, and the all-in legal-actions rule

Raise amount is "raise to" (the total bet the player is making it), not a raise increment. Once a player is all-in, the facing player's only legal actions are fold/call — never raise, per the corrected spec rule (there's no opponent stack left for a raise to be meaningful against).

**Files:**
- Modify: `src/table.py` (fill in the `raise` branch of `applyAction`; `legalActions` already excludes `raise` once the opponent is all-in from Task 5 — this task adds tests proving it and adds the raise-execution logic)
- Modify: `test/test_table.py` (append tests)

**Interfaces:**
- Consumes: `minRaiseTo`, `maxRaiseTo` from Task 5.
- Produces: `applyAction(seat, 'raise', amount)` fully functional; reopens `actedThisStreet` for the opponent when a real raise occurs.

- [ ] **Step 1: Write the failing tests**

Append to `test/test_table.py`:
```python
    def test_apply_action_raise_updates_state_and_reopens_opponent(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 300)
        assert table.players[button].betThisStreet == 300
        assert table.players[button].stackSize == 9700
        assert table.currentBet == 300
        assert table.lastRaiseSize == 200  # raised by 200 over the 100 bb
        assert table.toAct == bb
        assert table.players[bb].actedThisStreet is False

    def test_apply_action_raise_below_min_raises_value_error(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        try:
            table.applyAction(button, 'raise', 150)  # min raise-to is 200 (100 + 100)
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_apply_action_raise_above_stack_raises_value_error(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        try:
            table.applyAction(button, 'raise', 20000)
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_all_in_for_less_caps_raise_minimum(self):
        table = Table(2, startingStack=250, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        table.applyAction(button, 'raise', 250)  # shoves for less than a full min-raise (200 -> would be 300)
        assert table.players[button].stackSize == 0
        assert table.players[button].allIn is True

    def test_facing_all_in_only_fold_or_call_legal(self):
        table = Table(2, startingStack=250, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 250)
        assert table.legalActions(bb) == ['fold', 'call']

    def test_second_raise_must_be_at_least_previous_raise_size(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 300)  # raise size 200, currentBet 300
        try:
            table.applyAction(bb, 'raise', 450)  # min raise-to is 300 + 200 = 500
            assert False, "expected ValueError"
        except ValueError:
            pass
        table.applyAction(bb, 'raise', 500)
        assert table.currentBet == 500
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: FAIL — `raise` branch raises `NotImplementedError`.

- [ ] **Step 3: Implement the raise branch**

In `src/table.py`, replace:
```python
        elif action == 'raise':
            raise NotImplementedError("raise is implemented in Task 6")
```
with:
```python
        elif action == 'raise':
            opponent = self.players[1 - seat]
            minTo = self.minRaiseTo(seat)
            maxTo = self.maxRaiseTo(seat)
            if amount is None or amount < minTo or amount > maxTo:
                raise ValueError(f"Raise to {amount} is not legal (min {minTo}, max {maxTo}).")
            raiseSize = amount - self.currentBet
            delta = amount - player.betThisStreet
            player.commitChips(delta)
            self.lastRaiseSize = max(self.lastRaiseSize, raiseSize)
            self.currentBet = player.betThisStreet
            opponent.actedThisStreet = False
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: PASS, 27 tests.

- [ ] **Step 5: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass.

- [ ] **Step 6: Commit**

```bash
cd /home/audie/Poker
git add src/table.py test/test_table.py
git commit -m "Implement Table.applyAction raise with min-raise and all-in rules"
```

---

### Task 7: `isBettingRoundComplete()` and `advanceStreet()`

A betting round is complete when only one non-folded player remains, when every remaining non-folded player is all-in, or when every non-folded, non-all-in player has acted this street and their bets are equal (this correctly requires the big-blind option: after the button just calls preflop, the BB hasn't acted yet even though bets are equal). `advanceStreet()` deals the next street's community cards and resets street-scoped betting state, with the non-button seat acting first.

**Files:**
- Modify: `src/table.py` (add `isBettingRoundComplete`, `advanceStreet`, and a private `_setFirstToActPostflop`)
- Modify: `test/test_table.py` (append tests)

**Interfaces:**
- Consumes: `Street` enum, `Player.resetForStreet()`.
- Produces: `Table.isBettingRoundComplete() -> bool`; `Table.advanceStreet() -> None` (raises `ValueError` if called on the river).

- [ ] **Step 1: Write the failing tests**

Append to `test/test_table.py`:
```python
    def test_betting_round_not_complete_after_only_sb_calls(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        assert table.isBettingRoundComplete() is False

    def test_betting_round_complete_after_bb_checks_option(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        assert table.isBettingRoundComplete() is True

    def test_betting_round_complete_when_one_player_folded(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'fold')
        assert table.isBettingRoundComplete() is True

    def test_betting_round_complete_when_all_active_players_all_in(self):
        table = Table(2, startingStack=250, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 250)
        table.applyAction(bb, 'call')
        assert table.isBettingRoundComplete() is True

    def test_advance_street_deals_flop_and_resets_first_to_act(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        table.advanceStreet()
        assert table.street == Street.FLOP
        assert len(table.board.board) == 3
        assert table.toAct == bb
        assert table.currentBet == 0
        assert table.players[button].betThisStreet == 0
        assert table.players[bb].betThisStreet == 0

    def test_advance_street_turn_then_river_deals_one_card_each(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        table.applyAction((table.button + 1) % 2, 'check')
        table.advanceStreet()
        assert len(table.board.board) == 3
        table.advanceStreet()
        assert table.street == Street.TURN
        assert len(table.board.board) == 4
        table.advanceStreet()
        assert table.street == Street.RIVER
        assert len(table.board.board) == 5

    def test_advance_street_past_river_raises(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.advanceStreet()
        table.advanceStreet()
        table.advanceStreet()
        try:
            table.advanceStreet()
            assert False, "expected ValueError"
        except ValueError:
            pass
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: FAIL — `isBettingRoundComplete`/`advanceStreet` don't exist yet.

- [ ] **Step 3: Implement**

Add to `Table` (place after `applyAction`):
```python
    def isBettingRoundComplete(self) -> bool:
        active = [p for p in self.players if not p.folded]
        if len(active) <= 1:
            return True
        contesting = [p for p in active if not p.allIn]
        if not contesting:
            return True
        highestBet = max(p.betThisStreet for p in active)
        return all(p.actedThisStreet and p.betThisStreet == highestBet for p in contesting)

    def _setFirstToActPostflop(self):
        for player in self.players:
            player.resetForStreet()
        self.currentBet = 0
        self.lastRaiseSize = self.bigBlind
        self.toAct = (self.button + 1) % self.numPlayers

    def advanceStreet(self):
        if self.street == Street.PREFLOP:
            self.board.dealToBoard(3)
            self.street = Street.FLOP
        elif self.street == Street.FLOP:
            self.board.dealToBoard()
            self.street = Street.TURN
        elif self.street == Street.TURN:
            self.board.dealToBoard()
            self.street = Street.RIVER
        else:
            raise ValueError("Cannot advance past the river.")
        self._setFirstToActPostflop()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: PASS, 34 tests.

- [ ] **Step 5: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass.

- [ ] **Step 6: Commit**

```bash
cd /home/audie/Poker
git add src/table.py test/test_table.py
git commit -m "Add Table.isBettingRoundComplete and advanceStreet"
```

---

### Task 8: `isHandComplete()` and `resolveShowdown()`

Returns uncalled excess before computing the pot (this is correct for both the fold case and the all-in-for-less case — see spec's Betting Rules section), then either awards the pot to the last non-folded player or runs the showdown via the existing `Evaluator`, splitting ties evenly with the odd chip going to the first-listed winner.

**Files:**
- Modify: `src/table.py` (add `import evaluator as ev`, `isHandComplete`, `resolveShowdown`, private `_returnUncalledExcess`)
- Modify: `test/test_table.py` (append tests, including a full end-to-end hand)

**Interfaces:**
- Consumes: `evaluator.determineHandStrength(hand: List[Card], board: List[Card]) -> HandStrength` (existing, comparable via `<`/`==`).
- Produces: `Table.isHandComplete() -> bool`; `Table.resolveShowdown() -> dict` with keys `winners: List[int]` (player numbers) and `pot: int`. Mutates `player.stackSize` for the winner(s).

- [ ] **Step 1: Write the failing tests**

Append to `test/test_table.py`:
```python
    def test_hand_complete_when_one_player_folded(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'fold')
        assert table.isHandComplete() is True

    def test_hand_not_complete_mid_streets(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        table.applyAction((table.button + 1) % 2, 'check')
        assert table.isHandComplete() is False

    def test_hand_complete_after_river_betting_closes(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        table.advanceStreet()
        table.applyAction(table.toAct, 'check')
        table.applyAction(table.toAct, 'check')
        table.advanceStreet()
        table.applyAction(table.toAct, 'check')
        table.applyAction(table.toAct, 'check')
        table.advanceStreet()
        table.applyAction(table.toAct, 'check')
        table.applyAction(table.toAct, 'check')
        assert table.isHandComplete() is True

    def test_resolve_showdown_awards_pot_to_sole_remaining_player_on_fold(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'fold')
        result = table.resolveShowdown()
        assert result['winners'] == [bb]
        assert result['pot'] == 150
        assert table.players[bb].stackSize == 10050
        assert table.players[button].stackSize == 9950

    def test_resolve_showdown_returns_uncalled_excess_on_fold(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 1000)
        table.applyAction(bb, 'fold')
        result = table.resolveShowdown()
        assert result['pot'] == 1100  # button's 1000 + bb's 100, not 1000+1000
        assert table.players[button].stackSize == 9900

    def test_resolve_showdown_returns_uncalled_excess_on_all_in_for_less(self):
        # Deterministic hands/board (bypassing startNewHand's random deal) so the
        # winner and every stack size are exactly predictable.
        table = Table(
            hands=[Hand('AsAh'), Hand('2c2d')],
            board=[Card('Kd'), Card('7h'), Card('3s'), Card('9c'), Card('4d')],
            startingStack=10000, smallBlind=50, bigBlind=100,
        )
        table.players[1].stackSize = 300  # short stack
        table.street = Street.PREFLOP
        table.lastRaiseSize = table.bigBlind
        table._postBlinds()
        table.applyAction(0, 'raise', 2000)
        table.applyAction(1, 'call')
        assert table.players[1].stackSize == 0
        assert table.players[0].totalBetThisHand == 2000
        result = table.resolveShowdown()
        assert table.players[0].totalBetThisHand == 300  # excess 1700 returned before payout
        assert result['winners'] == [0]  # pocket aces beats pocket twos on this board
        assert result['pot'] == 600
        assert table.players[0].stackSize == 10300
        assert table.players[1].stackSize == 0

    def test_resolve_showdown_splits_pot_on_tie(self):
        # Board itself is a royal flush, so both hole cards are irrelevant and
        # the two hands are guaranteed to tie exactly.
        table = Table(
            hands=[Hand('2c3d'), Hand('4s5c')],
            board=[Card('Ah'), Card('Kh'), Card('Qh'), Card('Jh'), Card('Th')],
            startingStack=10000, smallBlind=50, bigBlind=100,
        )
        table.street = Street.PREFLOP
        table.lastRaiseSize = table.bigBlind
        table._postBlinds()
        table.applyAction(0, 'call')
        table.applyAction(1, 'check')
        result = table.resolveShowdown()
        assert set(result['winners']) == {0, 1}
        assert result['pot'] == 200
        assert table.players[0].stackSize == 10000
        assert table.players[1].stackSize == 10000
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: FAIL — `isHandComplete`/`resolveShowdown` don't exist yet.

- [ ] **Step 3: Implement**

At the top of `src/table.py`, add:
```python
import evaluator as ev
```

Add to `Table` (place after `advanceStreet`):
```python
    def isHandComplete(self) -> bool:
        active = [p for p in self.players if not p.folded]
        if len(active) <= 1:
            return True
        return self.street == Street.RIVER and self.isBettingRoundComplete()

    def _returnUncalledExcess(self):
        p0, p1 = self.players
        diff = p0.totalBetThisHand - p1.totalBetThisHand
        if diff > 0:
            p0.stackSize += diff
            p0.totalBetThisHand -= diff
        elif diff < 0:
            p1.stackSize += -diff
            p1.totalBetThisHand -= -diff

    def resolveShowdown(self) -> dict:
        self._returnUncalledExcess()
        potTotal = sum(p.totalBetThisHand for p in self.players)
        active = [p for p in self.players if not p.folded]

        if len(active) == 1:
            winner = active[0]
            winner.stackSize += potTotal
            return {'winners': [winner.number], 'pot': potTotal}

        strengths = [ev.determineHandStrength(p.hand.hand, self.board.board) for p in active]
        best = max(strengths)
        winners = [p for p, s in zip(active, strengths) if s == best]
        share = potTotal // len(winners)
        remainder = potTotal - share * len(winners)
        for i, winner in enumerate(winners):
            winner.stackSize += share + (1 if i < remainder else 0)
        return {'winners': [w.number for w in winners], 'pot': potTotal}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_table.py -v`
Expected: PASS, all tests in the file green.

- [ ] **Step 5: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass, including `test/test_equity_calculator.py` (confirms `import evaluator as ev` in `table.py` did not introduce a circular import, thanks to Task 1).

- [ ] **Step 6: Commit**

```bash
cd /home/audie/Poker
git add src/table.py test/test_table.py
git commit -m "Add Table.isHandComplete and resolveShowdown with uncalled-bet return"
```

---

## Phase B: Protocol, Server, Client

### Task 9: `pytest.ini` update and `Server/protocol.py`

Plain dict-building functions plus `encode`/`decode` for the JSON-lines wire format from the spec — no dataclasses, this is intentionally thin. Also adds `Server/` to pytest's `pythonpath` so later integration tests can `import server`/`import client` directly (in-process), matching the spec's "in-process" testing approach.

**Files:**
- Modify: `pytest.ini`
- Create: `Server/protocol.py`
- Test: `test/test_protocol.py` (new)

**Interfaces:**
- Produces: `encode(message: dict) -> bytes`, `decode(line: bytes) -> dict`, and one builder function per message type from the spec's protocol section: `join`, `welcome`, `state`, `hand_result`, `error`, `opponent_disconnected`, `opponent_sitting_out`, `opponent_left`, `session_end`, `action`, `sit_out`, `sit_in`, `quit_message`.

- [ ] **Step 1: Update `pytest.ini`**

Replace the full file:
```ini
[pytest]
testpaths = test
pythonpath = src Server
```

- [ ] **Step 2: Write the failing tests**

Create `test/test_protocol.py`:
```python
import protocol as p


class TestProtocol:
    def test_encode_decode_roundtrip(self):
        message = p.welcome(seat=0, token="abc123", stack=10000, sb=50, bb=100)
        line = p.encode(message)
        assert line.endswith(b"\n")
        assert p.decode(line) == message

    def test_join_with_no_token(self):
        message = p.join(username="audie")
        assert message == {"type": "join", "username": "audie", "token": None}

    def test_join_with_token(self):
        message = p.join(username="audie", token="abc123")
        assert message["token"] == "abc123"

    def test_state_message_shape(self):
        message = p.state(
            street="preflop", board=[], pot=150, to_act=0,
            stacks=[9950, 9900], current_bet=100, call_amount=50,
            legal_actions=["fold", "call", "raise"],
        )
        assert message["type"] == "state"
        assert message["legal_actions"] == ["fold", "call", "raise"]

    def test_action_message_with_amount(self):
        message = p.action("raise", amount=300)
        assert message == {"type": "action", "action": "raise", "amount": 300}

    def test_action_message_without_amount(self):
        message = p.action("fold")
        assert message == {"type": "action", "action": "fold", "amount": None}

    def test_error_message(self):
        assert p.error("not your turn") == {"type": "error", "message": "not your turn"}

    def test_sit_out_and_sit_in(self):
        assert p.sit_out("next_bb") == {"type": "sit_out", "when": "next_bb"}
        assert p.sit_in() == {"type": "sit_in"}

    def test_quit_message(self):
        assert p.quit_message() == {"type": "quit"}

    def test_opponent_status_messages(self):
        assert p.opponent_disconnected(30) == {"type": "opponent_disconnected", "timeout": 30}
        assert p.opponent_sitting_out(120, True) == {
            "type": "opponent_sitting_out", "time_remaining": 120, "voluntary": True,
        }
        assert p.opponent_left("quit") == {"type": "opponent_left", "reason": "quit"}

    def test_session_end_message(self):
        message = p.session_end("bust", [0, 20000])
        assert message == {"type": "session_end", "reason": "bust", "final_stacks": [0, 20000]}

    def test_hand_result_message(self):
        message = p.hand_result(
            board=["Kd", "7h", "3s", "9c", "4d"],
            hole_cards={"0": ["As", "Ah"], "1": ["2c", "2d"]},
            winners=[0], pot=600, stacks=[10300, 0],
        )
        assert message["winners"] == [0]
        assert message["hole_cards"]["0"] == ["As", "Ah"]
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_protocol.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'protocol'`.

- [ ] **Step 4: Implement**

Create `Server/protocol.py`:
```python
import json
from typing import Optional


def encode(message: dict) -> bytes:
    return (json.dumps(message) + "\n").encode("utf-8")


def decode(line: bytes) -> dict:
    return json.loads(line.decode("utf-8"))


def join(username: str, token: Optional[str] = None) -> dict:
    return {"type": "join", "username": username, "token": token}


def welcome(seat: int, token: str, stack: int, sb: int, bb: int) -> dict:
    return {"type": "welcome", "seat": seat, "token": token, "stack": stack, "sb": sb, "bb": bb}


def state(street: str, board: list, pot: int, to_act: int, stacks: list,
          current_bet: int, call_amount: int, legal_actions: list) -> dict:
    return {
        "type": "state", "street": street, "board": board, "pot": pot,
        "to_act": to_act, "stacks": stacks, "current_bet": current_bet,
        "call_amount": call_amount, "legal_actions": legal_actions,
    }


def hand_result(board: list, hole_cards: dict, winners: list, pot: int, stacks: list) -> dict:
    return {
        "type": "hand_result", "board": board, "hole_cards": hole_cards,
        "winners": winners, "pot": pot, "stacks": stacks,
    }


def error(message: str) -> dict:
    return {"type": "error", "message": message}


def action(action: str, amount: Optional[int] = None) -> dict:
    return {"type": "action", "action": action, "amount": amount}


def opponent_disconnected(timeout: int) -> dict:
    return {"type": "opponent_disconnected", "timeout": timeout}


def opponent_sitting_out(time_remaining: int, voluntary: bool) -> dict:
    return {"type": "opponent_sitting_out", "time_remaining": time_remaining, "voluntary": voluntary}


def opponent_left(reason: str) -> dict:
    return {"type": "opponent_left", "reason": reason}


def session_end(reason: str, final_stacks: list) -> dict:
    return {"type": "session_end", "reason": reason, "final_stacks": final_stacks}


def sit_out(when: str) -> dict:
    return {"type": "sit_out", "when": when}


def sit_in() -> dict:
    return {"type": "sit_in"}


def quit_message() -> dict:
    return {"type": "quit"}
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_protocol.py -v`
Expected: PASS, 11 tests.

- [ ] **Step 6: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass.

- [ ] **Step 7: Commit**

```bash
cd /home/audie/Poker
git add pytest.ini Server/protocol.py test/test_protocol.py
git commit -m "Add JSON-lines protocol module and Server to pytest pythonpath"
```

---

### Task 10: `Server/hand_log.py` — structured hand-history logging

One JSON record per completed hand, appended to a JSONL file. Server-side only, per the spec's non-goal on client-side persistence beyond the reconnect token.

**Files:**
- Create: `Server/hand_log.py`
- Test: `test/test_hand_log.py` (new)

**Interfaces:**
- Produces: `HandLogger(path: str)` with `log_hand(record: dict) -> None`.

- [ ] **Step 1: Write the failing tests**

Create `test/test_hand_log.py`:
```python
import json
import os
import tempfile

from hand_log import HandLogger


class TestHandLogger:
    def test_log_hand_appends_one_json_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "hands", "session.jsonl")
            logger = HandLogger(path)
            logger.log_hand({"hand_number": 1, "pot": 200})
            logger.log_hand({"hand_number": 2, "pot": 350})

            with open(path) as f:
                lines = f.readlines()
            assert len(lines) == 2
            assert json.loads(lines[0]) == {"hand_number": 1, "pot": 200}
            assert json.loads(lines[1]) == {"hand_number": 2, "pot": 350}

    def test_log_hand_creates_parent_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nested", "dir", "session.jsonl")
            logger = HandLogger(path)
            logger.log_hand({"hand_number": 1})
            assert os.path.exists(path)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_hand_log.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'hand_log'`.

- [ ] **Step 3: Implement**

Create `Server/hand_log.py`:
```python
import json
import os
from threading import Lock


class HandLogger:
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self._lock = Lock()

    def log_hand(self, record: dict):
        with self._lock:
            with open(self.path, "a") as f:
                f.write(json.dumps(record) + "\n")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_hand_log.py -v`
Expected: PASS, 2 tests.

- [ ] **Step 5: Commit**

```bash
cd /home/audie/Poker
git add Server/hand_log.py test/test_hand_log.py
git commit -m "Add HandLogger for server-side JSONL hand history"
```

---

### Task 11: `Server/accounts.py` — persistent bankroll store

A JSON file mapping `username -> balance`, with atomic writes (write to a temp file, then `os.replace`) so a crash mid-save can't corrupt it. Balances can go negative — no cap tied to buy-in, per the spec.

**Files:**
- Create: `Server/accounts.py`
- Test: `test/test_accounts.py` (new)

**Interfaces:**
- Produces: `AccountStore(path: str)` with `balance(username: str) -> int`, `buy_in(username: str, amount: int) -> int`, `cash_out(username: str, amount: int) -> int` (both return the new balance).

- [ ] **Step 1: Write the failing tests**

Create `test/test_accounts.py`:
```python
import os
import tempfile

from accounts import AccountStore


class TestAccountStore:
    def test_new_account_has_zero_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            assert store.balance("audie") == 0

    def test_buy_in_deducts_from_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            new_balance = store.buy_in("audie", 1000)
            assert new_balance == -1000
            assert store.balance("audie") == -1000

    def test_buy_in_can_go_negative(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            store.buy_in("audie", 500)
            new_balance = store.buy_in("audie", 1000)
            assert new_balance == -1500

    def test_cash_out_credits_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            store.buy_in("audie", 1000)
            new_balance = store.cash_out("audie", 1300)
            assert new_balance == 300

    def test_balances_persist_across_store_instances(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "accounts.json")
            store1 = AccountStore(path)
            store1.buy_in("audie", 1000)
            store2 = AccountStore(path)
            assert store2.balance("audie") == -1000

    def test_accounts_are_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            store.buy_in("audie", 1000)
            assert store.balance("opponent") == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /home/audie/Poker && python -m pytest test/test_accounts.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'accounts'`.

- [ ] **Step 3: Implement**

Create `Server/accounts.py`:
```python
import json
import os
from threading import Lock


class AccountStore:
    def __init__(self, path: str):
        self.path = path
        self._lock = Lock()
        if os.path.exists(path):
            with open(path) as f:
                self._balances: dict = json.load(f)
        else:
            self._balances = {}

    def _save(self):
        tmp_path = self.path + ".tmp"
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(tmp_path, "w") as f:
            json.dump(self._balances, f)
        os.replace(tmp_path, self.path)

    def balance(self, username: str) -> int:
        with self._lock:
            return self._balances.get(username, 0)

    def buy_in(self, username: str, amount: int) -> int:
        with self._lock:
            self._balances[username] = self._balances.get(username, 0) - amount
            self._save()
            return self._balances[username]

    def cash_out(self, username: str, amount: int) -> int:
        with self._lock:
            self._balances[username] = self._balances.get(username, 0) + amount
            self._save()
            return self._balances[username]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/audie/Poker && python -m pytest test/test_accounts.py -v`
Expected: PASS, 6 tests.

- [ ] **Step 5: Commit**

```bash
cd /home/audie/Poker
git add Server/accounts.py test/test_accounts.py
git commit -m "Add AccountStore for persistent player bankrolls"
```

---

### Task 12: `Server/server.py` — full session server

This is the orchestration layer: a thread-per-connection TCP server with one reader thread per seat feeding a shared event queue, and the main thread running the single-writer game loop (only the main thread ever mutates `Table`, so there's no lock contention on game state). Covers the full connection state machine from the spec (`ACTIVE` / `DISCONNECTED_IN_HAND` / `SITTING_OUT` / `LEFT`), token-based reconnect, voluntary sit-out, accounts, and hand logging in one pass — a threaded socket server doesn't decompose into small isolated TDD steps the way `Table` did, so this task is one implementation step verified by manual smoke test here and by the automated integration tests in Tasks 14-15.

**Files:**
- Modify: `Server/server.py` (full rewrite, currently the 36-line stub)

**Interfaces:**
- Consumes: `Table`/`Player`/`Street` (Phase A), `protocol` (Task 9), `HandLogger` (Task 10), `AccountStore` (Task 11).
- Produces: `PokerServer(host, port, stack, sb, bb, sitout_duration, data_dir)` with `.start()`; a `main()` CLI entry point with `--host --port --stack --sb --bb --sitout-duration --data-dir`.

- [ ] **Step 1: Write the full implementation**

Replace `Server/server.py` entirely:
```python
import argparse
import os
import queue
import secrets
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

import protocol as proto
from accounts import AccountStore
from hand_log import HandLogger
from table import Table

IN_HAND_DISCONNECT_TIMEOUT = 30
DEFAULT_SITOUT_DURATION = 300


class Seat:
    def __init__(self, index):
        self.index = index
        self.username = None
        self.token = None
        self.conn = None
        self.status = 'EMPTY'
        self.pending_sit_out = None
        self.deadline = None


class PokerServer:
    def __init__(self, host, port, stack, sb, bb, sitout_duration, data_dir,
                 in_hand_timeout=IN_HAND_DISCONNECT_TIMEOUT):
        self.host = host
        self.port = port
        self.stack = stack
        self.sb = sb
        self.bb = bb
        self.sitout_duration = sitout_duration
        self.in_hand_timeout = in_hand_timeout
        self.table = Table(2, startingStack=stack, smallBlind=sb, bigBlind=bb)
        self.accounts = AccountStore(os.path.join(data_dir, 'accounts.json'))
        self.hand_log = HandLogger(os.path.join(data_dir, 'hands', f'{int(time.time())}.jsonl'))
        self.seats = [Seat(0), Seat(1)]
        self.events = queue.Queue()
        self.lock = threading.Lock()

    def start(self):
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((self.host, self.port))
        server_socket.listen(5)
        threading.Thread(target=self._accept_loop, args=(server_socket,), daemon=True).start()
        self._run_session()

    def _accept_loop(self, server_socket):
        while True:
            conn, _ = server_socket.accept()
            threading.Thread(target=self._handle_connection, args=(conn,), daemon=True).start()

    def _handle_connection(self, conn):
        buffer = b""
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    message = proto.decode(line)
                    if message['type'] == 'join':
                        self._handle_join(conn, message)
                    else:
                        seat = self._seat_for_conn(conn)
                        if seat is not None:
                            self.events.put((seat.index, message))
        except (ConnectionError, OSError):
            pass
        finally:
            seat = self._seat_for_conn(conn)
            if seat is not None and seat.conn is conn:
                self.events.put((seat.index, {'type': '_disconnected'}))

    def _seat_for_conn(self, conn):
        for seat in self.seats:
            if seat.conn is conn:
                return seat
        return None

    def _handle_join(self, conn, message):
        with self.lock:
            token = message.get('token')
            seat = next((s for s in self.seats if token is not None and s.token == token), None)
            if seat is None:
                seat = next((s for s in self.seats if s.status == 'EMPTY'), None)
                if seat is None:
                    conn.sendall(proto.encode(proto.error("Table is full.")))
                    conn.close()
                    return
                seat.token = secrets.token_hex(8)
                seat.username = message['username']
                self.accounts.buy_in(seat.username, self.stack)
                self.table.players[seat.index].stackSize = self.stack
            seat.conn = conn
            seat.status = 'ACTIVE'
            seat.deadline = None
            conn.sendall(proto.encode(proto.welcome(
                seat=seat.index, token=seat.token,
                stack=self.table.players[seat.index].stackSize, sb=self.sb, bb=self.bb,
            )))
        self.events.put((seat.index, {'type': '_reconnected'}))

    def _run_session(self):
        while True:
            if not self._wait_for_both_active():
                return
            self._apply_pending_sit_outs()
            if not all(s.status == 'ACTIVE' for s in self.seats):
                continue
            self.table.startNewHand()
            self._broadcast_state()
            self._play_hand()
            result = self.table.resolveShowdown()
            self._log_and_broadcast_result(result)
            if self._check_bust_or_left():
                return

    def _wait_for_both_active(self) -> bool:
        # Also covers the initial bootstrap wait for both seats to join: an
        # EMPTY seat blocks here the same way a SITTING_OUT one does, just
        # with no deadline (waits indefinitely for the first join).
        while not all(s.status == 'ACTIVE' for s in self.seats):
            if any(s.status == 'LEFT' for s in self.seats):
                self._end_session('opponent_left')
                return False
            waitingSeat = next((s for s in self.seats if s.status == 'SITTING_OUT'), None)
            timeout = None if waitingSeat is None or waitingSeat.deadline is None \
                else max(0, waitingSeat.deadline - time.time())
            try:
                seatIndex, message = self.events.get(timeout=timeout)
            except queue.Empty:
                if waitingSeat is not None:
                    self._on_deadline_elapsed(waitingSeat)
                continue
            self._handle_event(seatIndex, message)
        return True

    def _apply_pending_sit_outs(self):
        bbSeatIndex = (self.table.button + 1) % 2
        for seat in self.seats:
            if seat.pending_sit_out == 'next_hand':
                seat.pending_sit_out = None
                self._enter_sitout(seat, voluntary=True)
            elif seat.pending_sit_out == 'next_bb' and seat.index == bbSeatIndex:
                seat.pending_sit_out = None
                self._enter_sitout(seat, voluntary=True)

    def _play_hand(self):
        while not self.table.isHandComplete():
            if self.table.isBettingRoundComplete():
                self.table.advanceStreet()
                self._broadcast_state()
                continue
            self._pump_until_action_applied()

    def _pump_until_action_applied(self):
        actingSeat = self.seats[self.table.toAct]
        while True:
            timeout = None if actingSeat.deadline is None else max(0, actingSeat.deadline - time.time())
            try:
                seatIndex, message = self.events.get(timeout=timeout)
            except queue.Empty:
                self._on_deadline_elapsed(actingSeat)
                if actingSeat.status == 'LEFT' or self.table.isHandComplete():
                    return
                continue
            applied = self._handle_event(seatIndex, message)
            if applied and seatIndex == actingSeat.index:
                return
            if self.table.isHandComplete():
                return

    def _handle_event(self, seatIndex, message) -> bool:
        seat = self.seats[seatIndex]
        msgType = message['type']

        if msgType == '_disconnected':
            self._on_disconnect(seat)
        elif msgType == '_reconnected':
            self._on_reconnect(seat)
        elif msgType == 'quit':
            self._on_leave(seat, reason='quit')
        elif msgType == 'sit_out':
            self._on_voluntary_sit_out(seat, message['when'])
        elif msgType == 'sit_in':
            self._on_sit_in(seat)
        elif msgType == 'action':
            if seatIndex != self.table.toAct:
                if seat.conn is not None:
                    seat.conn.sendall(proto.encode(proto.error("It is not your turn.")))
                return False
            try:
                self.table.applyAction(seatIndex, message['action'], message.get('amount'))
                self._broadcast_state()
                return True
            except ValueError as exc:
                seat.conn.sendall(proto.encode(proto.error(str(exc))))
                return False
        return False

    def _on_disconnect(self, seat):
        seat.conn = None
        if seat.status != 'ACTIVE':
            return
        playerStillInHand = not self.table.players[seat.index].folded and not self.table.isHandComplete()
        if playerStillInHand:
            seat.status = 'DISCONNECTED_IN_HAND'
            seat.deadline = time.time() + self.in_hand_timeout
            self._notify_opponent(seat, proto.opponent_disconnected(self.in_hand_timeout))
        else:
            self._on_leave(seat, reason='disconnected')

    def _on_deadline_elapsed(self, seat):
        if seat.status == 'DISCONNECTED_IN_HAND':
            self.table.players[seat.index].folded = True
            self._enter_sitout(seat, voluntary=False)
        elif seat.status == 'SITTING_OUT':
            self._on_leave(seat, reason='sitout_timeout')

    def _enter_sitout(self, seat, voluntary):
        seat.status = 'SITTING_OUT'
        seat.deadline = time.time() + self.sitout_duration
        self._notify_opponent(seat, proto.opponent_sitting_out(self.sitout_duration, voluntary=voluntary))

    def _on_voluntary_sit_out(self, seat, when):
        if when == 'immediately':
            if not self.table.players[seat.index].folded and not self.table.isHandComplete():
                self.table.players[seat.index].folded = True
            self._enter_sitout(seat, voluntary=True)
        else:
            seat.pending_sit_out = when

    def _on_sit_in(self, seat):
        seat.status = 'ACTIVE'
        seat.deadline = None
        seat.pending_sit_out = None
        self._broadcast_state()

    def _on_reconnect(self, seat):
        self._broadcast_state()

    def _on_leave(self, seat, reason):
        seat.status = 'LEFT'
        player = self.table.players[seat.index]
        if not player.folded and not self.table.isHandComplete():
            player.folded = True
        if seat.username is not None:
            self.accounts.cash_out(seat.username, player.stackSize)
            player.stackSize = 0
        self._notify_opponent(seat, proto.opponent_left(reason))

    def _check_bust_or_left(self):
        busted = any(p.stackSize == 0 for p in self.table.players)
        if busted:
            self._end_session('bust')
            return True
        if any(s.status == 'LEFT' for s in self.seats):
            self._end_session('opponent_left')
            return True
        return False

    def _end_session(self, reason):
        finalStacks = [p.stackSize for p in self.table.players]
        for seat in self.seats:
            if seat.status not in ('LEFT', 'EMPTY') and seat.username is not None:
                self.accounts.cash_out(seat.username, self.table.players[seat.index].stackSize)
        message = proto.encode(proto.session_end(reason, finalStacks))
        for seat in self.seats:
            if seat.conn is not None:
                try:
                    seat.conn.sendall(message)
                except OSError:
                    pass

    def _notify_opponent(self, seat, message):
        opponent = self.seats[1 - seat.index]
        if opponent.conn is not None:
            try:
                opponent.conn.sendall(proto.encode(message))
            except OSError:
                pass

    def _broadcast_state(self):
        for seat in self.seats:
            if seat.conn is None:
                continue
            toAct = self.table.toAct
            message = proto.state(
                street=self.table.street.name.lower() if self.table.street else None,
                board=[str(c) for c in self.table.board.board],
                pot=sum(p.totalBetThisHand for p in self.table.players),
                to_act=toAct,
                stacks=[p.stackSize for p in self.table.players],
                current_bet=self.table.currentBet,
                call_amount=self.table.callAmount(toAct) if toAct is not None else 0,
                legal_actions=self.table.legalActions(toAct) if toAct is not None else [],
            )
            try:
                seat.conn.sendall(proto.encode(message))
            except OSError:
                pass

    def _log_and_broadcast_result(self, result):
        record = {
            'hand_number': self.table.handNumber,
            'board': [str(c) for c in self.table.board.board],
            'hole_cards': {str(p.number): [str(c) for c in p.hand.hand] for p in self.table.players},
            'winners': result['winners'],
            'pot': result['pot'],
            'stacks': [p.stackSize for p in self.table.players],
        }
        self.hand_log.log_hand(record)
        message = proto.encode(proto.hand_result(
            board=record['board'], hole_cards=record['hole_cards'],
            winners=result['winners'], pot=result['pot'], stacks=record['stacks'],
        ))
        for seat in self.seats:
            if seat.conn is not None:
                try:
                    seat.conn.sendall(message)
                except OSError:
                    pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=12345)
    parser.add_argument('--stack', type=int, default=10000)
    parser.add_argument('--sb', type=int, default=50)
    parser.add_argument('--bb', type=int, default=100)
    parser.add_argument('--sitout-duration', type=int, default=DEFAULT_SITOUT_DURATION)
    parser.add_argument('--data-dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'))
    args = parser.parse_args()

    server = PokerServer(args.host, args.port, args.stack, args.sb, args.bb, args.sitout_duration, args.data_dir)
    server.start()


if __name__ == '__main__':
    main()
```

- [ ] **Step 2: Sanity-check the module imports cleanly**

Run: `cd /home/audie/Poker && python -c "import sys; sys.path.insert(0, 'Server'); sys.path.insert(0, 'src'); import server"`
Expected: no output, no traceback.

- [ ] **Step 3: Commit**

```bash
cd /home/audie/Poker
git add Server/server.py
git commit -m "Implement PokerServer: session loop, betting, reconnect, accounts"
```

Full behavioral verification of this task happens in Tasks 14-15 (automated) and the manual smoke test in Task 16.

---

### Task 13: `Server/client.py` — terminal client

Single-threaded, using `select.select()` to multiplex between the socket and stdin — this avoids the race condition of two threads both trying to read the terminal (one for turn-prompts, one for out-of-turn `quit`/`sit_out`/`sit_in` commands). This relies on `select` supporting `sys.stdin` as a file descriptor, which is a Unix/Linux/macOS technique (fine for this environment).

**Files:**
- Modify: `Server/client.py` (full rewrite, currently the 17-line stub)

**Interfaces:**
- Consumes: `protocol` module (Task 9).
- Produces: `PokerClient(host, port, username)` with `.run()`; CLI entry point `python client.py <username> [host] [port]`. Persists its reconnect token to `Server/.session_token.json`.

- [ ] **Step 1: Write the full implementation**

Replace `Server/client.py` entirely:
```python
import json
import os
import select
import socket
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

import protocol as proto

TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.session_token.json')


class PokerClient:
    def __init__(self, host, port, username):
        self.host = host
        self.port = port
        self.username = username
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.seat = None
        self.buffer = b""
        self.legal_actions = []
        self.call_amount = 0

    def _load_token(self):
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE) as f:
                data = json.load(f)
            if data.get('host') == self.host and data.get('port') == self.port:
                return data.get('token')
        return None

    def _save_token(self, token):
        with open(TOKEN_FILE, 'w') as f:
            json.dump({'host': self.host, 'port': self.port, 'token': token}, f)

    def connect(self):
        self.sock.connect((self.host, self.port))
        token = self._load_token()
        self.sock.sendall(proto.encode(proto.join(self.username, token)))
        message = self._read_message()
        if message['type'] == 'error':
            print(f"Could not join: {message['message']}")
            sys.exit(1)
        self.seat = message['seat']
        self._save_token(message['token'])
        print(f"Joined as seat {self.seat} with stack {message['stack']} (blinds {message['sb']}/{message['bb']})")

    def _read_message(self):
        while b"\n" not in self.buffer:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("Server closed the connection.")
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        return proto.decode(line)

    def run(self):
        self.connect()
        while True:
            readable, _, _ = select.select([self.sock, sys.stdin], [], [])
            if self.sock in readable:
                self._handle_message(self._read_message())
            if sys.stdin in readable:
                self._handle_stdin_line(sys.stdin.readline())

    def _handle_stdin_line(self, line):
        parts = line.strip().lower().split()
        if not parts:
            return
        verb = parts[0]
        if verb == 'quit':
            self.sock.sendall(proto.encode(proto.quit_message()))
        elif verb == 'sitout':
            when = parts[1] if len(parts) > 1 else 'immediately'
            self.sock.sendall(proto.encode(proto.sit_out(when)))
        elif verb == 'sitin':
            self.sock.sendall(proto.encode(proto.sit_in()))
        elif verb in self.legal_actions:
            amount = int(parts[1]) if verb == 'raise' and len(parts) > 1 else None
            self.sock.sendall(proto.encode(proto.action(verb, amount)))
        else:
            print(f"Unrecognized command: {' '.join(parts)}")

    def _handle_message(self, message):
        msgType = message['type']
        if msgType == 'state':
            self._render_state(message)
            if message['to_act'] == self.seat:
                self.legal_actions = message['legal_actions']
                self.call_amount = message['call_amount']
                prompt = f"Your turn. Legal actions: {', '.join(self.legal_actions)}"
                if 'call' in self.legal_actions:
                    prompt += f" (call amount: {self.call_amount})"
                print(prompt)
            else:
                self.legal_actions = []
        elif msgType == 'hand_result':
            self._render_hand_result(message)
        elif msgType == 'opponent_disconnected':
            print(f"Opponent disconnected. Waiting up to {message['timeout']}s for them to reconnect...")
        elif msgType == 'opponent_sitting_out':
            kind = "voluntarily" if message['voluntary'] else "after disconnecting"
            print(f"Opponent is sitting out ({kind}). Table paused for up to {message['time_remaining']}s.")
        elif msgType == 'opponent_left':
            print(f"Opponent left the table ({message['reason']}).")
        elif msgType == 'session_end':
            print(f"Session ended: {message['reason']}. Final stacks: {message['final_stacks']}")
            sys.exit(0)
        elif msgType == 'error':
            print(f"Error: {message['message']}")

    def _render_state(self, message):
        print()
        print(f"Street: {message['street']}  Board: {' '.join(message['board']) or '(none)'}  Pot: {message['pot']}")
        print(f"Stacks: P0={message['stacks'][0]} P1={message['stacks'][1]}")

    def _render_hand_result(self, message):
        print(f"Showdown — board: {' '.join(message['board'])}")
        for seatNumber, cards in message['hole_cards'].items():
            print(f"  P{seatNumber}: {' '.join(cards)}")
        print(f"Winner(s): {message['winners']}  Pot: {message['pot']}")
        print(f"Stacks: P0={message['stacks'][0]} P1={message['stacks'][1]}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python client.py <username> [host] [port]")
        sys.exit(1)
    username = sys.argv[1]
    host = sys.argv[2] if len(sys.argv) > 2 else 'localhost'
    port = int(sys.argv[3]) if len(sys.argv) > 3 else 12345
    PokerClient(host, port, username).run()


if __name__ == '__main__':
    main()
```

- [ ] **Step 2: Sanity-check the module imports cleanly**

Run: `cd /home/audie/Poker && python -c "import sys; sys.path.insert(0, 'Server'); sys.path.insert(0, 'src'); import client"`
Expected: no output, no traceback.

- [ ] **Step 3: Commit**

```bash
cd /home/audie/Poker
git add Server/client.py
git commit -m "Implement terminal PokerClient with select-based input multiplexing"
```

---

### Task 14: Integration test — full hand happy path

Spins up a real `PokerServer` in a background thread and drives it with two raw sockets (deliberately not `PokerClient`, to keep this test at the protocol level, independent of terminal rendering). First adds a one-line testability fix to `server.py`: `start()` needs to expose the actual bound port when `port=0` is requested, so the test doesn't need to guess a free port.

**Files:**
- Modify: `Server/server.py` (one line in `start()`)
- Create: `test/test_server_integration.py`

**Interfaces:**
- Consumes: `PokerServer` (Task 12), `protocol` (Task 9).

- [ ] **Step 1: Expose the bound port**

In `Server/server.py`, in `start()`, change:
```python
        server_socket.bind((self.host, self.port))
        server_socket.listen(5)
```
to:
```python
        server_socket.bind((self.host, self.port))
        self.port = server_socket.getsockname()[1]
        server_socket.listen(5)
```

- [ ] **Step 2: Write the integration test**

Create `test/test_server_integration.py`:
```python
import select
import socket
import tempfile
import threading
import time

import protocol as proto
from server import PokerServer


def _connect_and_join(port, username):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect(('localhost', port))
    sock.sendall(proto.encode(proto.join(username)))
    return sock


class TestServerIntegration:
    def test_full_hand_happy_path(self):
        server = PokerServer('localhost', 0, stack=10000, sb=50, bb=100,
                              sitout_duration=300, data_dir=tempfile.mkdtemp())
        threading.Thread(target=server.start, daemon=True).start()

        deadline = time.time() + 5
        while server.port == 0 and time.time() < deadline:
            time.sleep(0.05)

        sock0 = _connect_and_join(server.port, 'alice')
        sock1 = _connect_and_join(server.port, 'bob')
        buffers = {sock0: b"", sock1: b""}

        def try_read(sock):
            if b"\n" not in buffers[sock]:
                return None
            line, buffers[sock] = buffers[sock].split(b"\n", 1)
            return proto.decode(line)

        def fill_buffers(sockets, timeout):
            readable, _, _ = select.select(sockets, [], [], timeout)
            for sock in readable:
                chunk = sock.recv(4096)
                if chunk:
                    buffers[sock] += chunk

        welcome0 = None
        while welcome0 is None:
            fill_buffers([sock0], 5)
            welcome0 = try_read(sock0)
        welcome1 = None
        while welcome1 is None:
            fill_buffers([sock1], 5)
            welcome1 = try_read(sock1)

        seatFor = {sock0: welcome0['seat'], sock1: welcome1['seat']}
        assert set(seatFor.values()) == {0, 1}

        handResult = None
        deadline = time.time() + 10
        while handResult is None and time.time() < deadline:
            pending = [s for s in (sock0, sock1) if b"\n" in buffers[s]]
            if not pending:
                fill_buffers([sock0, sock1], 1)
                pending = [s for s in (sock0, sock1) if b"\n" in buffers[s]]
            for sock in pending:
                message = try_read(sock)
                if message is None:
                    continue
                if message['type'] == 'state' and message['to_act'] == seatFor[sock]:
                    action = 'check' if 'check' in message['legal_actions'] else 'call'
                    sock.sendall(proto.encode(proto.action(action)))
                elif message['type'] == 'hand_result':
                    handResult = message

        assert handResult is not None
        assert sum(handResult['stacks']) == 20000
```

- [ ] **Step 3: Run the test**

Run: `cd /home/audie/Poker && python -m pytest test/test_server_integration.py -v -s`
Expected: PASS, 1 test, within the 10s deadline. If it times out, the most likely cause is a message ordering assumption in `_broadcast_state`/`_play_hand` — check server logs (add temporary `print()` statements if needed) before assuming the test itself is wrong.

- [ ] **Step 4: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass.

- [ ] **Step 5: Commit**

```bash
cd /home/audie/Poker
git add Server/server.py test/test_server_integration.py
git commit -m "Add end-to-end integration test for a full heads-up hand"
```

---

### Task 15: Integration test — disconnect, auto-fold, sit-out, reconnect

Uses short timeouts (`in_hand_timeout=1`, `sitout_duration=2`) so the test runs in a couple of seconds instead of the real 30s/5min defaults. Drives the disconnect by simply closing a raw socket mid-hand, and proves the full `ACTIVE -> DISCONNECTED_IN_HAND -> SITTING_OUT -> ACTIVE` cycle via the messages the surviving connection receives, then reconnects with the saved token before the sit-out window closes.

**Files:**
- Create: `test/test_reconnect_integration.py`

**Interfaces:**
- Consumes: `PokerServer(..., in_hand_timeout=...)` (Task 12, extended above), `protocol` (Task 9).

- [ ] **Step 1: Write the test**

Create `test/test_reconnect_integration.py`:
```python
import select
import socket
import tempfile
import threading
import time

import protocol as proto
from server import PokerServer


def _connect_and_join(port, username, token=None):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect(('localhost', port))
    sock.sendall(proto.encode(proto.join(username, token)))
    return sock


def _read_one(sock, buffers, timeout):
    deadline = time.time() + timeout
    while b"\n" not in buffers[sock]:
        remaining = max(0, deadline - time.time())
        if remaining == 0:
            raise TimeoutError("no message received in time")
        readable, _, _ = select.select([sock], [], [], remaining)
        if not readable:
            raise TimeoutError("no message received in time")
        chunk = sock.recv(4096)
        if not chunk:
            raise ConnectionError("socket closed")
        buffers[sock] += chunk
    line, buffers[sock] = buffers[sock].split(b"\n", 1)
    return proto.decode(line)


def _read_until(sock, buffers, msgType, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        message = _read_one(sock, buffers, deadline - time.time())
        if message['type'] == msgType:
            return message
    raise TimeoutError(f"never received a '{msgType}' message")


class TestReconnectIntegration:
    def test_disconnect_autofold_sitout_then_reconnect(self):
        server = PokerServer('localhost', 0, stack=10000, sb=50, bb=100,
                              sitout_duration=2, data_dir=tempfile.mkdtemp(), in_hand_timeout=1)
        threading.Thread(target=server.start, daemon=True).start()
        deadline = time.time() + 5
        while server.port == 0 and time.time() < deadline:
            time.sleep(0.05)

        buffers = {}
        sockA = _connect_and_join(server.port, 'alice')
        buffers[sockA] = b""
        welcomeA = _read_one(sockA, buffers, 5)
        sockB = _connect_and_join(server.port, 'bob')
        buffers[sockB] = b""
        welcomeB = _read_one(sockB, buffers, 5)

        seats = {welcomeA['seat']: (sockA, welcomeA['token']), welcomeB['seat']: (sockB, welcomeB['token'])}
        assert set(seats.keys()) == {0, 1}

        # Whichever seat acts first preflop is the one we'll disconnect.
        firstState = _read_until(sockA if welcomeA['seat'] in seats else sockB, buffers, 'state', 5)
        actingSeatIndex = firstState['to_act']
        disconnectingSock, disconnectingToken = seats[actingSeatIndex]
        stayingSock, _ = seats[1 - actingSeatIndex]

        disconnectingSock.close()

        disconnectMsg = _read_until(stayingSock, buffers, 'opponent_disconnected', 5)
        assert disconnectMsg['timeout'] == 1

        sitoutMsg = _read_until(stayingSock, buffers, 'opponent_sitting_out', 5)
        assert sitoutMsg['voluntary'] is False
        assert sitoutMsg['time_remaining'] == 2

        # Reconnect within the sit-out window using the saved token.
        newSock = _connect_and_join(server.port, 'alice', token=disconnectingToken)
        buffers[newSock] = b""
        rejoinWelcome = _read_one(newSock, buffers, 5)
        assert rejoinWelcome['seat'] == actingSeatIndex
        assert rejoinWelcome['token'] == disconnectingToken

        resumedState = _read_until(stayingSock, buffers, 'state', 5)
        assert resumedState is not None  # table resumed and broadcast state again
```

- [ ] **Step 2: Run the test**

Run: `cd /home/audie/Poker && python -m pytest test/test_reconnect_integration.py -v -s`
Expected: PASS, 1 test, in a few seconds (not 30s/5min — the short timeouts are doing their job).

- [ ] **Step 3: Run the full suite**

Run: `cd /home/audie/Poker && python -m pytest -q`
Expected: All pass.

- [ ] **Step 4: Commit**

```bash
cd /home/audie/Poker
git add test/test_reconnect_integration.py
git commit -m "Add integration test for disconnect/auto-fold/sit-out/reconnect"
```

---

### Task 16: `.gitignore` for runtime data, and a manual two-terminal smoke test

Server-generated data (`accounts.json`, hand-history logs) and the client's saved reconnect token are runtime state, not source — they shouldn't be committed. Then a manual pass playing a real hand across two terminals, since this is the actual feature being built and the automated tests don't substitute for driving it as a user would.

**Files:**
- Modify: `.gitignore`

**Interfaces:** none (no code).

- [ ] **Step 1: Update `.gitignore`**

Append to `/home/audie/Poker/.gitignore`:
```
data/
Server/.session_token.json
```

- [ ] **Step 2: Commit**

```bash
cd /home/audie/Poker
git add .gitignore
git commit -m "Ignore server runtime data and client session tokens"
```

- [ ] **Step 3: Manual smoke test**

In one terminal:
```bash
cd /home/audie/Poker
python Server/server.py --host localhost --port 12345 --stack 10000 --sb 50 --bb 100
```

In a second terminal:
```bash
cd /home/audie/Poker
python Server/client.py alice localhost 12345
```

In a third terminal:
```bash
cd /home/audie/Poker
python Server/client.py bob localhost 12345
```

Play at least one full hand to showdown (or a fold) end to end. Confirm: both clients show matching pot/board/stack numbers after each action; the acting player's terminal is the only one prompted; `hand_result` prints hole cards and a winner on both sides; a new hand deals automatically afterward.

Then, since Task 15's automated coverage only exercises the disconnect/auto-fold/sit-out/reconnect path, manually exercise the two paths that aren't automated anywhere: in one client, type `sitout next_hand` between hands and confirm the table pauses (no new hand deals) until that client types `sitin`; and separately, type `quit` mid-session and confirm the other client receives `opponent_left` and the server's session loop ends (or reports `session_end`). Check `data/hands/<timestamp>.jsonl` and `data/accounts.json` were created and contain sensible records.

This step has no pass/fail command to run — it's a judgment call. If anything looks wrong (numbers don't match between the two terminals, a prompt appears on the wrong side, the board doesn't render), that's a real bug to fix before considering this plan complete, not a cosmetic issue to note and move past.

---

## Summary

| Task | Deliverable |
|------|-------------|
| 1 | Fix circular-import risk in `evaluator.py` |
| 2 | `Player` gains betting state |
| 3 | `Table.players` is the source of truth; `Table.hands` is a compat view |
| 4 | `Table.startNewHand()`: blinds, deal, turn order |
| 5 | `Table.legalActions`/`applyAction` for fold/check/call |
| 6 | `Table.applyAction` raise, min-raise, all-in rule |
| 7 | `Table.isBettingRoundComplete`/`advanceStreet` |
| 8 | `Table.isHandComplete`/`resolveShowdown`, uncalled-bet return |
| 9 | `Server/protocol.py` |
| 10 | `Server/hand_log.py` |
| 11 | `Server/accounts.py` |
| 12 | `Server/server.py` — full session server |
| 13 | `Server/client.py` — terminal client |
| 14 | Integration test: full hand happy path |
| 15 | Integration test: disconnect/sit-out/reconnect |
| 16 | `.gitignore` + manual two-terminal smoke test |

