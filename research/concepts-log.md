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

## 2026-07-29: base (vanilla) CFR's algorithm, in depth

**Concept:** the full mechanics of vanilla CFR, requested as a much more
in-depth walkthrough than the 2026-07-05 summary entry, tying the
formalism directly to `solver/cfr/vanilla.py`'s actual implementation
rather than describing the algorithm in the abstract.

**Explanation:** built up in five stages, all re-verified directly against
the fetched PDFs (not recalled): (1) plain normal-form regret matching
(Hart & Mas-Colell 2000, via Neller & Lanctot's rock-paper-scissors worked
example, Section 2.4 of that paper), including why proportional-to-positive-
regret with a uniform fallback is the update rule and a concrete numeric
trace of it; (2) why flattening an extensive-form game to normal form to
apply that directly is exponential (product, not sum, of each information
set's branching factor across all of a player's information sets), which is
the obstacle CFR exists to route around; (3) the formal machinery: history,
information set, reach probability, counterfactual reach probability
(strip out player i's own contribution, treat it as 1), counterfactual
value, counterfactual regret, cumulative regret, and Equation 5's
regret-matching formula turning cumulative regret into next iteration's
strategy (all per Section 3.3 of Neller & Lanctot 2013); (4) Algorithm 1's
recursive traversal mapped line by line onto `solver/cfr/vanilla.py`'s
`cfr()` function, including the specific asymmetry that regret updates are
weighted by the *opponent's* reach probability while strategy-sum updates
are weighted by the player's *own* reach probability, and why (regret is a
counterfactual "what if I'd deviated" question that shouldn't be weighted
by my own choice; the strategy sum is a real time-average of my own actual
play); (5) the "average strategy converges, not the current strategy" point
Neller & Lanctot call out as commonly misunderstood, and why `train()`
therefore only normalizes `strategy_sum` at the end rather than ever
reporting `strategy` directly.

**Important nuance surfaced this run:** Algorithm 1's general pseudocode
loops over players `i` in the outer training loop, calling `CFR(h, i, ...)`
once per player per iteration and gating each traversal's regret update
with `if P(h) = i`. The paper's own worked Kuhn poker Java code (Section
3.4) does not do this: it calls `cfr()` once per iteration for a single
chance-sampled deal, and updates whichever player owns the *current* node
in that one pass, for every node. `solver/cfr/vanilla.py` matches this
simplified single-pass, chance-sampled version (the actual worked example),
not the more general per-player-traversal pseudocode as literally written.
This resolves what would otherwise be a source of confusion when comparing
the pseudocode text to the code.

**Grounded in:** `papers.md` rows "An Introduction to Counterfactual Regret
Minimization" (Neller, Lanctot, 2013: Sections 2 and 3, Algorithm 1, and
the Section 3.4 Kuhn poker worked example, the direct basis for
`solver/cfr/vanilla.py`) and "Regret Minimization in Games with Incomplete
Information" (Zinkevich, Johanson, Bowling, Piccione, 2007: Theorem 2, the
result that bounding per-information-set regret bounds overall regret,
already re-verified against the paper directly in the 2026-07-07 entry
above). The convergence guarantee's full proof (Theorem 4) remains
unverified per the TR07-14 row in `papers.md` (dead link); only the
conference paper's stated result and Neller & Lanctot's restatement of it
are relied on here, not a directly-read proof.

## 2026-07-29: predictive RM+ (Farina, Kroer, Sandholm 2020), full read ahead of implementing predictive_cfr_plus.py

**Concept:** the actual algorithm behind predictive RM+ (PRM+), read in full
ahead of building `solver/cfr/predictive_cfr_plus.py`, the same discipline
already applied before `cfr_plus.py` (read Tammelin's paper directly rather
than implement from the survey-log summary alone, since that earlier read
surfaced a structural detail, alternating updates, that mattered).

**Explanation, built up in the order the paper does it:**

1. Blackwell approachability (already indexed via Blackwell 1956) frames a
   repeated game with vector-valued payoffs: Player 1 wants the running
   average payoff to approach a target convex set. A halfspace is
   "forceable" if Player 1 has a single action guaranteeing the payoff lands
   in it regardless of the opponent; Blackwell's theorem says the target set
   is approachable exactly when every halfspace containing it is forceable.
2. The paper's central result: constructing a regret minimizer for a
   simplex (one player's mixed strategy at one decision point, exactly what
   `get_strategy` computes) can be reduced to playing a specific Blackwell
   approachability game. Solving that game by plugging in FTRL (a standard
   online-convex-optimization algorithm) as the underlying oracle reproduces
   plain regret matching (RM) exactly; plugging in OMD (online mirror
   descent) instead reproduces RM+ exactly. This is presented as genuinely
   surprising, since RM+ was discovered as an ad hoc fix to RM (avoid large
   negative regrets) and FTRL/OMD were developed independently in a
   different subfield.
3. FTRL and OMD both have known "predictive" (optimistic) variants that take
   a prediction of the next loss vector and bias the current decision toward
   it; if the prediction is accurate, the regret bound improves, in the
   limit of perfect predictions regret stops growing at all. Plugging
   predictive OMD into the same Blackwell-approachability construction from
   step 2 gives predictive RM+ (PRM+), the paper's main contribution.
4. The concrete algorithm (Algorithm 5 in the paper, with prediction m^t):
   at each step, compute `theta = max(z + <m, x_prev> * 1 - m, 0)` (the
   stored cumulative regret-plus `z`, nudged by the *predicted* regret
   vector before flooring at zero), normalize `theta` to get this
   iteration's strategy `x`, play it, then update the real persisted state
   using the *actual* observed loss exactly as in plain RM+:
   `z = max(z + <l, x> * 1 - l, 0)`. Only the strategy computation sees the
   prediction; the stored regret itself only ever tracks real outcomes.
   Setting `m = 0` recovers exactly Tammelin's RM+.
5. In their experiments, the prediction used is simply `m^t = l^(t-1)`, last
   iteration's actual regret vector, no learned model. This is directly
   portable to `cfr_plus.py`'s per-info-set structure, since `l^t` there is
   exactly the vector `(action_utils[i] - node_util)` for each action i,
   already computed every visit; predictive RM+ just means also remembering
   last visit's version of that vector per info set and adding it into the
   strategy computation before the regret-matching normalization.
6. The full benchmark algorithm in the paper, "PCFR+," combines PRM+ as the
   local regret minimizer with two further techniques: alternating updates
   (as true CFR+ already uses, which `cfr_plus.py` deliberately does not
   replicate) and quadratic averaging (weight iteration t's contribution to
   the average strategy by t^2 rather than linearly by t). The paper's own
   appendix ablation found linear and quadratic averaging perform similarly,
   concluding the speedup is "mostly due to the use of loss predictions,
   rather than the particular averaging of iterates." This licenses adding
   *only* the predictive term on top of `cfr_plus.py`'s existing linear
   averaging and simultaneous-update traversal for `predictive_cfr_plus.py`,
   isolating exactly one variable against the already-built stage, rather
   than changing three things at once and confounding which change caused
   any observed speedup.

**Important caveat surfaced this run, relevant to what the comparative test
should and shouldn't claim:** the paper explicitly reports "On Kuhn poker,
PCFR+ is extremely fast and the fastest of the algorithms" (Section 7),
which is good news for building this stage's demo on Kuhn poker
specifically. But on deeper poker games (Leduc, the River endgame) and
Liar's Dice, the paper finds a different algorithm not yet in this
project's scaffold, discounted CFR (DCFR), is fastest instead, and
predictive RM+'s advantage shrinks or nearly disappears. The paper
attributes this to strong private-information structure in those games,
without a confirmed general explanation. This means a convergence-speed
win on Kuhn poker (the only game `solver/games/` currently has) is real but
should not be presented as evidence predictive RM+ beats CFR+
unconditionally on poker generally, only that it does on the small,
information-light case actually being tested here.

**Grounded in:** `papers.md` row "Faster Game Solving via Predictive
Blackwell Approachability: Connecting Regret Matching and Mirror Descent"
(Farina, Kroer, Sandholm, 2020), read in full (all appendices) this run,
not just the abstract-level claim already on record. Builds on the
already-verified Blackwell 1956 row for the approachability framework.

## 2026-08-02: why Kuhn's equilibrium has the specific numbers it does

**Concept:** Kuhn's closed-form equilibrium (`solver/games/kuhn.py`'s
`EQUILIBRIUM_STRATEGY`) has three notable numeric relationships beyond the
free parameter alpha itself: bet(K) = 3 * bet(J), the second-to-act
player's Jack-bluff rate and Queen-call rate are both fixed at 1/3
regardless of alpha, and the first-to-act player's Queen-calls-after-check
rate is alpha + 1/3. None of these are arbitrary, and none were taken on
faith from the Wikipedia formula alone: each was checked by computing
expected values directly against `solver/games/kuhn.py`'s payoff function.

**Why bet(K) = 3 * bet(J):** this ratio is exactly the point where the
opponent's own Jack-bluffing decision (bet or check after being checked
to) is indifferent. Checked via total game value for the opponent's two
pure strategies (always bluff vs never bluff) at bet(K) = c * alpha for c
in {2, 3, 4}: c=2 makes checking strictly better for the opponent (game
value -0.0370 bluff vs -0.0648 check), c=4 makes bluffing strictly better
(-0.0741 vs -0.0463), and c=3 is the exact crossover (-0.0556 both ways,
matching -1/18 exactly). Below 3, a checked King is rarely a trap, so
bluffing pays off unconditionally and a genuine mix cannot survive; above
3, a checked King is a trap too often, so bluffing never pays and the
opponent would stop bluffing entirely.

**Why the two 1/3s:** each is calibrated to make a *different* player's
*different* decision indifferent, not the player doing the mixing. The
Jack's bluff rate (facing a check) is fixed at 1/3 because that is exactly
what makes the first-to-act player indifferent between calling and folding
a Queen after being bet into (checked directly: at bluff rate 0.333,
EV(call) = EV(fold) = -0.333; at 0.2, folding is better; at 0.5, calling
is better). The Queen's call rate (facing a bet) is fixed at 1/3 for the
mirror-image reason: it is exactly what makes the first-to-act player
indifferent between bluff-betting and checking a Jack as their very first
action (checked: at call rate 0.333, EV(bet) = EV(check) = -1.0 to the
Jack holder; away from 1/3 one option strictly dominates).

**Why Queen-calls-after-check = alpha + 1/3, and the honest limit of this
explanation:** unlike the other three relationships, this one is *not*
forced by any further indifference requirement. Checked directly: holding
alpha, bet(K) = 3*alpha, the Jack's bluff rate at 1/3, and the Queen's
defend rate at 1/3 all fixed, the total game value stays exactly -1/18 for
every tested Queen-calls-after-check probability from 0.0 to 1.0 (not just
alpha + 1/3). This decision is already indifferent once the other three
relationships hold, so alpha + 1/3 is one convenient way to fill an
already-free slot (it happens to scale with the same alpha that sets the
Jack's overall bluffing frequency), not a value pinned down by anyone
else's break-even point. This is presented on the webapp page as such,
rather than inventing a false symmetry with the other two derivations.

**Grounded in:** the equilibrium formula itself is the existing Wikipedia
citation in `papers.md` (Kuhn poker article) and `solver/games/kuhn.py`'s
`EQUILIBRIUM_STRATEGY`; the reasoning above is this project's own
verification against `solver/games/kuhn.py`'s payoff function and total
game value, not re-derived from any secondary source's explanation (none
of the fetched sources explain *why* the numbers are what they are, only
*what* they are).

## 2026-08-02: correction to the above: Qpb = alpha + 1/3 is forced, not free

**What was wrong:** the previous entry's claim that Queen-calls-after-check
(Qpb) is "already indifferent" and alpha + 1/3 merely "one convenient way
to fill an already-free slot" is incorrect. It was caught by a direct
challenge: if genuinely free, independent CFR training runs would settle
on visibly different Qpb values for the same alpha, since nothing would
constrain the choice. They don't. `solver/cfr/vanilla.py` trained across
10 seeds at 50,000 and 200,000 iterations each lands within about 0.02 of
alpha + 1/3 at 50k and within about 0.005 at 200k, with the residual
shrinking as training progresses, exactly what convergence toward a real
constraint looks like, not noise wandering a flat plateau.

**The actual bug:** the previous entry's verification held Jp (the
opponent's Jack-bluff rate) fixed at 1/3 and checked whether *total game
value* changed as Qpb varied. It doesn't, because player 1 (the one
choosing Qpb) is genuinely indifferent locally. But that only shows player
1 doesn't mind which Qpb they play. It never checked whether the
*opponent* still wants to keep bluffing at exactly 1/3 once Qpb moves.
They don't: checked directly (holding alpha = 1/6, Jp = 1/3, Qb = 1/3,
bet(K) = 3*alpha fixed, varying only Qpb), the opponent's own choice
between always-bluffing and never-bluffing a Jack is: strictly prefers
bluffing at Qpb = 0.0 or 0.3, exactly indifferent only at Qpb = alpha +
1/3 = 0.5, strictly prefers checking at Qpb = 0.7 or 1.0. Total value
staying flat for player 1 says nothing about whether the profile is still
a Nash equilibrium, since that requires *every* player's strategy to
remain a best response simultaneously, not just the one being varied.

**The corrected derivation, done with proper reach-probability
weighting:** the opponent, holding a Jack after player 0 checks, is
deciding whether to bluff. The chance player 0's checked hand is a King
rather than a Queen is not 1/2, it is weighted by how often each card
actually checks: P(Queen | checked) = 1/(2-3*alpha), P(King | checked) =
(1-3*alpha)/(2-3*alpha), since a King only checks with probability
1-3*alpha while a Queen always does. This weighting is the same
counterfactual reach probability CFR itself computes; a first attempt at
this derivation used a flat 1/2 for each (equivalent to assuming a King
checks exactly as often as a Queen) and got a flatly wrong answer, w =
1/3 with no alpha-dependence at all, contradicted immediately by both the
trained data above and by the earlier fetched formula. Setting
EV(bluff) = EV(check) for the opponent with the correct weighting and
solving for player 1's Qpb-calling probability w gives w = alpha + 1/3
exactly, matching Wikipedia's formula and the trained values.

**Corrected picture:** all four numbers exist to hold up *someone else's*
mix, never the mixing player's own payoff. Qb = 1/3 and Jp = 1/3 hold up
each other (Qb keeps player 1's Jack bet-or-check decision indifferent;
Jp keeps player 1's Qpb call-or-fold decision indifferent). bet(K) =
3*alpha and Qpb = alpha + 1/3 are not independent facts, they are two
halves of what keeps the *opponent's* Jp = 1/3 bluffing rate indifferent,
which is why both depend on alpha and neither can be explained alone. The
live webapp page and the earlier "convenient choice" framing were both
corrected to reflect this.

**Grounded in:** direct verification against `solver/games/kuhn.py`'s
payoff function (game-value comparison across strategies, not just the
previous entry's flat-total-value check) and against
`solver/cfr/vanilla.py` trained output across 10 seeds, cited above with
exact residuals. Supersedes the relevant claim in the entry immediately
above without editing it, per this log's append-only rule.
