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

## 2026-07-06 — "Multi-Nodal Regret Minimization" (not found)

**Concept:** "Multi-Nodal Regret Minimization" (user query, ahead of solver
scaffolding work).

**Explanation:** Two WebSearch passes (one narrowed to poker/CFR, one bare
phrase search) found no paper, framework, or author using this exact name.
It is not a recognized term in the CFR/regret-minimization literature
surveyed so far. It's possible the user means the well-established idea
that CFR decomposes whole-game regret into per-information-set ("node")
regret minimizers running independently and summing to convergence — see
the `counterfactual regret` entry above, which is precisely that mechanism
under its actual name — but that is a guess about intent, not a confirmed
match, and shouldn't be presented as a citation for "Multi-Nodal Regret
Minimization" itself. No row added to `papers.md`: there is nothing here
to verify or cite yet.

**Grounded in:** nothing — this entry records a negative result (no source
found), not a grounded explanation.

## 2026-07-07 — the paper itself: "Regret Minimization in Games with Incomplete Information"

**Concept:** what this specific paper (Zinkevich, Johanson, Bowling,
Piccione, NeurIPS 2007) actually contains, beyond just the counterfactual
regret mechanism already explained on 2026-07-05.

**Explanation:** Re-read directly from the downloaded PDF
(`research/papers/2007-zinkevich-regret-minimization-in-games.pdf`), not
recalled from memory.

- **Problem it's solving:** prior to this paper, large extensive-form games
  (poker being the running example) were solved either via linear
  programming over a realization-plan representation — linear in the
  number of game states rather than exponential, but still impractical at
  poker scale without heavy abstraction — or via Gordon's Lagrangian
  Hedging (LH) family of regret algorithms, which the paper builds on and
  generalizes. Regret minimization on its own wasn't new; applying it
  directly to an extensive-form game was impractical because converting
  the game to an equivalent normal-form game blows up the representation
  exponentially.
- **The actual contribution:** counterfactual regret sidesteps that blow-up
  by defining regret per information set rather than over the converted
  normal-form game, weighted by the counterfactual probability of reaching
  that information set. The paper's core result (its Theorem 2, in the
  paper's own numbering) is the standard regret-minimization guarantee
  applied to this setting: if both players' average overall regret is
  below epsilon, the resulting average strategy profile is a 2*epsilon
  (or similarly bounded) Nash equilibrium, and since a regret-minimizing
  algorithm's average regret goes to zero as the number of iterations goes
  to infinity, running CFR in self-play is a valid technique for computing
  an approximate Nash equilibrium.
- **What the paper demonstrates empirically:** applied to abstractions of
  limit Texas hold'em, it solves games with up to two orders of magnitude
  more states than prior methods could handle — this is the exact claim
  already recorded in `papers.md`, confirmed again here directly from the
  abstract and introduction text.

**Why this matters for the solver plan:** the paper's own framing —
regret minimization was already known, the contribution was making it
tractable on the actual game tree instead of an exponentially-larger
converted representation — is the reason `solver/cfr/vanilla.py` should be
built directly against information sets (per the scaffold decision), not
against any full normal-form conversion of Kuhn or Leduc.

**Grounded in:** `papers.md` row "Regret Minimization in Games with
Incomplete Information" (Zinkevich, Johanson, Bowling, Piccione, 2007),
re-verified this run directly against the paper's own abstract, introduction,
and Theorem 2 text.

## 2026-07-07 — normal-form conversion and why it's exponential (general background, not from any indexed paper)

**Concept:** what "converting an extensive-form game to normal form" means,
and why doing so is exponential in the number of decision points. Raised
because the 2007 Zinkevich et al. paper mentions the conversion in one
sentence (see entry above) without defining it.

**Explanation — flagged explicitly as standard game-theory background, not
sourced from any paper currently in `papers.md`:** an extensive-form game
represents play as a tree: sequential moves, with information sets marking
states a player can't distinguish between. Its normal-form equivalent
instead lists, for each player, every complete pure strategy — one
prescribed action for *every* information set that player could ever face,
including ones that strategy's own earlier choices would make unreachable
— as one row or column of a payoff matrix. For 2 players this is indeed a
2D table, but the axes are complete strategies, not individual moves.

The blowup: if a player has information sets I1..In with c1..cn choices
each, the number of pure strategies is the *product* c1 x c2 x ... x cn,
not the sum. Adding one more decision point multiplies the strategy count
by that decision point's branching factor rather than just adding a few
more rows/columns. Poker has an enormous number of information sets (every
distinct hand/board/betting-history combination), so this product is
astronomically large almost immediately — this is the "exponential
increase in representation size" the Zinkevich et al. paper's one sentence
refers to without elaborating. It's also precisely why CFR's approach
(work directly on the tree, track regret per information set locally)
exists: it avoids ever materializing this combinatorial product at all.

**Grounded in:** nothing paper-specific — this is general game theory
background clarifying a term the indexed 2007 paper uses but doesn't
define. No `papers.md` row applies or was added.
