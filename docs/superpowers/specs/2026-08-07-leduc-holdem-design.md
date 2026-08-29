# Leduc hold'em: game module and CFR parameterization — design

Status: approved, not yet implemented
Date: 2026-08-07
Repo: `~/Poker`
Related: `research/scaffold-log.md` (2026-07-05 entry establishes Leduc as the next game after Kuhn and says why)

## Purpose

Add Leduc hold'em as the second game in `solver/games/`, and parameterize the four verified `solver/cfr/` stages plus `exploitability.py` so a single implementation of each algorithm runs on both games.

The scaffold log's stated reason for choosing Leduc as the next step is that it "adds a second betting round and public and private cards, which forces the information-set representation to generalize, without yet requiring the abstraction techniques real hold'em needs."
That rationale is the whole point of this stage.
Duplicating the CFR modules per game would deliver a solved Leduc while skipping the generalization the stage exists to force, so the algorithms are parameterized instead.

## Non-goals

- No webapp page for Leduc.
  Leduc has 288 information sets against Kuhn's 12, so the Kuhn page's per-information-set meter grid does not transfer and the page needs a genuine visual rethink rather than a copy.
  That is separate follow-on work, alongside the existing task to clean up the Kuhn page's text content.
- No re-evaluation of MCCFR's per-iteration cost on the larger tree.
  This is the most interesting follow-up, since Leduc is where the sampling advantage should finally appear, but it is a measurement stage of its own.
- No indexing of DCFR or LCFR in `research/papers.md`.
  That gap has been open and non-blocking since 2026-07-07 and stays open.
- No card or action abstraction.
  Leduc is small enough to solve exactly.

## Rules variant

The literature standard, so results stay comparable to published Leduc numbers:

- Deck of 6 cards: two suits of three ranks, J, Q, K.
- Each player antes 1.
- Each player is dealt one private card.
- Betting round one.
- One public card is revealed.
- Betting round two.
- Fixed bet size 2 in round one, 4 in round two.
- Raise cap of 2 per round, meaning a bet and one raise.
- At showdown, a private card matching the public card's rank beats any unpaired holding.
- Otherwise the higher private rank wins.
- Equal ranks split, which is a genuine tie rather than a rounding artifact, since the deck has two suits per rank.

## Game protocol

Both `kuhn.py` and `leduc.py` expose the same six names, and the CFR modules call nothing else:

```
deal(rng)                     -> tuple of cards
current_player(history)       -> 0 or 1
is_terminal(history)          -> bool
legal_actions(history)        -> tuple of action characters
payoff(cards, history)        -> utility to player 0
info_set(cards, history)      -> str
```

CFR modules take the game module as their first argument.
`train(game, iterations, rng=None, node_counter=None)` replaces today's `train(iterations, ...)`, and the module-level `from solver.games.kuhn import ...` lines are removed.

Two parts of the protocol are new rather than renamed.

`legal_actions` becomes load-bearing for the first time.
It already exists in `kuhn.py` and no caller uses it, because both Kuhn actions are always legal.
Leduc must forbid folding when there is nothing to call and must cap raises, so every module that today iterates `ACTIONS` unconditionally has to iterate `legal_actions(history)` instead.

`info_set` moves into the game module.
`cards[player] + history` is a Kuhn-specific formula with no room for a public card.

### Per-information-set array sizing

Regret and strategy-sum arrays are sized to `len(legal_actions(history))` at the information set where they are created, not to a fixed global action count.

This works because the betting history is embedded in the information set, so the legal action set is constant across every visit to a given information set.
It avoids masking illegal actions and avoids reserving slots that must never receive probability mass.

`mccfr.py` additionally hard-codes a two-action sample (`sampled_index = 0 if rng.random() < strategy[0] else 1`) and needs a general categorical draw over the legal actions.

## State encoding

`cards` becomes a 3-tuple of private card for player 0, private card for player 1, and the public card.
All three are drawn upfront by `deal`.

`history` is a string of action characters with `/` marking the public-card reveal, for example `cr/cc`.
Actions are `f` for fold, `c` for check or call, and `r` for bet or raise.

Chance is sampled once per iteration rather than walked as a mid-tree node.
The public card is dealt upfront and simply becomes visible in the information set after the `/`.
This keeps Leduc consistent with how the project already describes its traversal as chance-sampled, and keeps the tree walk free of chance nodes.

`current_player(history)` is the count of actions in the current round modulo 2, since player 0 acts first in both rounds.

`info_set(cards, history)` is the acting player's private rank plus the history in round one, and the private rank plus the public rank plus the history in round two.

### Legal action rules

- With no bet outstanding, legal actions are `c` (check) and `r` (bet).
  Folding is not legal, since there is nothing to fold to.
- Facing a bet with raises remaining, legal actions are `f`, `c`, and `r`.
- Facing a bet at the raise cap, legal actions are `f` and `c`.

A round ends when both players check, when a call closes a bet, or when a player folds.
A fold is immediately terminal.
When round one ends without a fold, `/` is appended and round two begins.
When round two ends without a fold, the hand goes to showdown.

### Payoff

Contributions are tracked per player, starting at the ante of 1 each.

On a fold, the folding player loses everything they contributed and the other player gains that amount.
At showdown both players have contributed the same amount, since a betting round can only close with matched bets, so the winner gains the loser's contribution and a tie pays zero.

`payoff` returns utility to player 0 in every case, matching the existing Kuhn convention.

## The sign fix

The `-cfr(...)` negation on recursion has to be removed.

It assumes players strictly alternate, which the round boundary breaks.
If round one ends with player 0 calling a bet, for example on history `cr` followed by `c`, then player 0 also acts first in round two, so two consecutive decision nodes belong to the same player and the alternating negation produces a wrong sign.

Instead every recursive function returns utility to player 0 unconditionally, and each decision node applies its own sign when computing regret, positive for player 0 and negative for player 1.

This is the change most likely to introduce a subtle bug, since it touches the innermost update of four separately verified algorithms.
It is the reason the Kuhn regression net below is a hard requirement rather than a convenience.

## Exploitability

The upfront deal is sufficient for training but not for exploitability, which must be exact rather than sampled.

The public card is unknown during round one and known during round two, so beliefs are keyed jointly by opponent private card and public card.
At the `/` boundary the belief set splits into one branch per public card, each weighted by the remaining-deck probability of that card, and each branch is then evaluated with the public card treated as known.

Within a round the existing structure carries over: the best-responding player maximizes over their own legal actions against a fixed belief, and the opponent's nodes Bayes-update the belief per action branch according to their fixed average strategy.

## Verification

Leduc has no closed-form equilibrium, so Kuhn's verification playbook does not transfer.
No reference constant will be invented to stand in for one.

### Game module

Unit tests on `leduc.py` in isolation: legal actions at each betting state, the raise cap, round transitions, terminal detection, showdown outcomes including pairs and ties, and pot accounting on both fold and showdown paths.

A structural test asserts the information-set count is 288, derived rather than cited:

- Round one has 6 non-terminal decision histories: the empty history, `c`, `cr`, `crr`, `r`, and `rr`.
  With 3 private ranks that is 18 information sets.
- 5 round-one histories continue to round two: `cc`, `crc`, `crrc`, `rc`, and `rrc`.
  Each is followed by the same 6 decision histories, and round two information sets carry both a private and a public rank, giving 9 rank pairs.
  That is 5 times 6 times 9, or 270.
- Total 288.

A zero-sum test checks that payoffs sum to zero across all 120 equally likely deals, which is 6 choices for player 0's card, 5 for player 1's, and 4 for the public card.

### Solver

Exploitability trends toward zero as iterations grow.
The four algorithms independently agree on game value and on exploitability at a fixed iteration budget, which is the substitute for a closed-form anchor: four separate implementations converging on the same answer is meaningful evidence, where any one of them alone would not be.

Tolerances will be set from observed behavior and recorded, rather than copied from Kuhn's, since Leduc's tree is larger and convergence per iteration is expected to be slower.

### Refactor safety

Kuhn's existing tests must pass unchanged.
Beyond that, a seeded regression test asserts that trained output on Kuhn is identical before and after the refactor.

Bit-identical output requires the sequence of random draws to be untouched, which is expected to hold, since the refactor changes which module supplies `deal` and not how often it is called.
If it does not hold, that will be reported and explained rather than resolved by quietly loosening the assertion to an approximate comparison.

## Files

```
solver/games/leduc.py            new
solver/games/kuhn.py             add info_set(); legal_actions() gains a real caller
solver/cfr/vanilla.py            take game parameter; sign fix; legal_actions
solver/cfr/cfr_plus.py           same
solver/cfr/predictive_cfr_plus.py same
solver/cfr/mccfr.py              same, plus general categorical sampling
solver/cfr/exploitability.py     take game parameter; public-card belief split
solver/webapp.py                 update call sites only, no behavior change
test/test_leduc.py               new
test/test_kuhn.py                add info_set coverage
test/test_*_cfr*.py              run each algorithm on both games
test/test_exploitability.py      extend to Leduc
```

## Implementation order

1. `solver/games/leduc.py` with its full test suite, standalone and with no solver involvement.
   This is independently verifiable and is the piece most likely to contain rule errors.
2. Parameterize `vanilla.py` alone, including the sign fix, and confirm the Kuhn regression test passes bit-identically.
   This validates the protocol against the simplest algorithm before it is applied four more times.
3. Parameterize `cfr_plus.py`, `predictive_cfr_plus.py`, and `mccfr.py`.
4. Parameterize `exploitability.py`, including the public-card belief split.
5. Run all four algorithms on Leduc, record observed convergence, and set tolerances from it.
6. Append a `research/scaffold-log.md` entry recording the stage, the protocol decision, and any finding that contradicts expectation.
