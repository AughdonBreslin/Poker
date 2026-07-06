# Concepts log

Append-only. One entry per `research-explain` run. Never edit or delete a
past entry — corrections go in a new entry.

## 2026-07-05 — counterfactual regret (dry-run validation of the skill itself)

**Concept:** counterfactual regret, and why minimizing it per information
set is enough to converge to a Nash equilibrium in a large extensive-form
game.

**Explanation:** In an extensive-form game with imperfect information, a
player can't just track regret for the game as a whole — the game tree is
too large and the player only observes their own information sets (the
game states they can't distinguish between, given what they've seen).
Counterfactual regret decomposes overall regret into a separate regret term
per information set: how much a player would gain, in expectation, by
switching to a given action at that information set on iterations reached
with the current strategy, weighted by the counterfactual probability of
reaching it. The key result is that if every information set's regret is
kept low (via a local regret-matching update), the overall average regret
is bounded too — so running many iterations of self-play with this local
update drives the average strategy toward a Nash equilibrium, without ever
needing to reason about regret over the whole tree at once. This is what
let CFR scale to poker variants with far more states than prior
whole-game-regret approaches could handle.

**Grounded in:** `papers.md` row "Regret Minimization in Games with
Incomplete Information" (Zinkevich, Johanson, Bowling, Piccione, 2007).
