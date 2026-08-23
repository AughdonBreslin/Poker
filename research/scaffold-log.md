# Scaffold log

Append-only. One entry per `research-scaffold` run. Never edit or delete a
past entry — corrections go in a new entry.

## 2026-07-05 — initial solver layout + toy-game rationale (dry-run validation of the skill itself)

**Decision:** Start a new top-level `solver/` package (separate from the
existing `src/` equity-calculation code) laid out as:

- `solver/games/` — game definitions, one module per game (`kuhn.py`,
  `leduc.py` later), each exposing the extensive-form tree: information
  sets, legal actions, chance nodes, terminal payoffs.
- `solver/cfr/` — the algorithm itself: vanilla CFR first (`vanilla.py`),
  matching the regret-matching update described in the Zinkevich et al.
  2007 paper (`papers.md`); CFR+'s regret-floor-and-iteration-weighting
  variant (`cfr_plus.py`) once vanilla CFR is working end-to-end.
- `solver/run.py` — drives N iterations of self-play CFR on a chosen game
  and reports the converged average strategy.

**Rationale for starting with Kuhn poker before Leduc or real hold'em:**
Kuhn poker has 3 cards, 2 players, one betting round, and a handful of
information sets — small enough to hand-verify the converged strategy
against the known closed-form Nash equilibrium, which is the only way to
confirm a from-scratch CFR implementation is actually correct before
trusting it on anything larger. Leduc hold'em (6 cards, 2 betting rounds)
is the natural next step once Kuhn is verified: it adds a second betting
round and public + private cards, which forces the information-set
representation to generalize, without yet requiring the abstraction
techniques (card/action bucketing) that real hold'em needs. This staged
scope is consistent with why Bowling et al. 2015 needed CFR+ specifically
to make heads-up limit hold'em tractable at all (`papers.md`) — abstraction
and algorithmic speedups become necessary exactly at the point where the
game stops being hand-verifiable, so verifying correctness on Kuhn/Leduc
first is what makes the later jump trustworthy rather than a leap of faith.

**Carried forward from survey-log.md (2026-07-05):** Monte Carlo CFR,
Libratus, DeepStack, and Deep CFR are still unread. None of them change the
Kuhn-first decision above, but MCCFR specifically should be read before
`solver/cfr/` grows past vanilla CFR + CFR+, since sampling is what makes
CFR tractable on anything bigger than Leduc.

**Stall check:** Only one entry exists in each log so far (all from this
same dry-run validation pass) — not enough history for a 3-entry stall
check yet. This entry itself is a concrete scaffold decision, so the
project is not stalled as of this run.

## 2026-07-06 — sequence `solver/cfr/` by algorithm stage, reserve a `solver/deep/` stage

**Decision:** Revise the `solver/cfr/` layout from the previous entry to an
explicit three-stage build order, each stage gated on the previous one
passing its own correctness check before moving on:

1. `vanilla.py` — as already decided, matching Zinkevich et al. 2007
   (`papers.md`). Verified against Kuhn poker's closed-form equilibrium.
2. `cfr_plus.py` — Tammelin 2014's regret-floor + iteration-weighting.
   Verified by confirming it converges faster than `vanilla.py` on the same
   Kuhn/Leduc games, not by re-deriving correctness from scratch (CFR+'s
   correctness argument builds on vanilla CFR's).
3. `mccfr.py` — external-sampling MCCFR (Lanctot et al. 2009, `papers.md`).
   This is the stage that actually matters for scaling past Leduc: MCCFR
   trades more iterations for much cheaper per-iteration cost by sampling
   instead of full-tree traversal, which is the property that makes
   anything bigger than Leduc computationally tractable at all. Verified by
   confirming its output strategy matches `vanilla.py`/`cfr_plus.py` on
   Kuhn/Leduc (same equilibrium, found via sampling instead of exhaustive
   traversal) before trusting it on a game too large to cross-check
   exhaustively.

**New: reserve (not yet build) a `solver/deep/` stage**, to be started only
after all three `solver/cfr/` stages are verified on Leduc. This run's
survey closed the gap flagged last time — sampling plus function
approximation — with four papers that resolve what this stage should
contain when the time comes:

- Target implementation: **SD-CFR** (Steinberger 2019), not vanilla Deep
  CFR (Brown et al. 2019). SD-CFR drops Deep CFR's separate average-strategy
  network, which `papers.md` records as both lower approximation error and
  better empirically — no reason to build the more complex predecessor
  first when the simplified successor is documented as strictly better.
- **DREAM** (Steinberger, Lerer, Brown 2020) is the relevant variant if
  `solver/games/` ever needs a game defined by simulation rather than an
  exact hand-built tree (DREAM's whole contribution is not needing a
  perfect simulator) — not needed for Kuhn/Leduc, where the tree is
  hand-built anyway, but worth naming now so the `solver/games/` interface
  isn't accidentally designed in a way that assumes exact-tree access only.
- **ReBeL** (Brown, Bakhtin, Lerer, Gong 2020) is the eventual target for
  combining `solver/deep/` with real-time search once the project moves
  toward actual no-limit hold'em scale — its belief-state generalization is
  what Libratus/DeepStack/Pluribus each solved with more bespoke,
  game-specific engineering; ReBeL is the more general version of the same
  idea and the better long-term reference given this project's multiplayer
  goal.
- Libratus (2018), DeepStack (2017), and Pluribus (2019) stay reference
  material for *why* real-time re-solving matters at full-game scale, not
  implementation targets yet — none of their bespoke engineering is needed
  until `solver/cfr/` and `solver/deep/` are both verified on Leduc.

**Carried forward:** survey-log's last entry (2026-07-06) found no further
survey target queued — the sampling/function-approximation gap this
decision resolves was the only open thread. The "Multi-Nodal Regret
Minimization" concept entry (2026-07-06) carries no actionable thread
forward; it was a negative result with nothing to build on.

**Stall check:** the 3 entries immediately before this one were two survey
runs and one concept entry with zero scaffold decisions in between —
by the letter of the check, that was a stall, and the previous survey
entry said so explicitly. This entry ends it: it's a concrete structural
decision (three-stage `solver/cfr/` ordering, a named-and-justified
`solver/deep/` target, explicit non-targets) grounded in six papers.
Project is not stalled as of this run.

## 2026-07-07 — insert a predictive-RM+ speed stage into `solver/cfr/`

**Decision:** revise the `solver/cfr/` build order from the 2026-07-06 entry
to insert a fourth stage between `cfr_plus.py` and `mccfr.py`:

1. `vanilla.py` — unchanged (Zinkevich et al. 2007, `papers.md`).
2. `cfr_plus.py` — unchanged (Tammelin 2014, `papers.md`): plain RM+
   (regret floored at zero) plus iteration weighting.
3. **New:** `predictive_cfr_plus.py` — predictive RM+ (Farina, Kroer,
   Sandholm 2020, `papers.md`). This is not a new algorithm family, it's a
   refinement of stage 2's own regret-matching rule: Farina et al. show RM
   and RM+ are what you get from running FTRL/OMD to select the halfspace
   forced in the underlying Blackwell approachability game (Blackwell
   1956, `papers.md`), and that applying the *predictive* variant of
   FTRL/OMD to that same connection gives predictive RM+, which converges
   up to two-plus orders of magnitude faster than CFR+/DCFR/LCFR on most
   poker benchmarks. Verification for this stage is a speed comparison, not
   a correctness re-check: confirm `predictive_cfr_plus.py` reaches the
   same Kuhn/Leduc equilibrium as `cfr_plus.py` (already-established
   correctness carries over, since it's the same RM+ family under a
   predictive online-learning wrapper) in meaningfully fewer iterations.
4. `mccfr.py` — unchanged in content, renumbered from stage 3 to stage 4
   (Lanctot et al. 2009, `papers.md`).

**Why it's inserted here rather than elsewhere:** predictive RM+ and MCCFR
improve two independent things — convergence rate per iteration versus cost
per iteration (sampling) — so they're kept as separate, individually
verifiable stages rather than combined into one. Ordering the speed
refinement (stage 3) before the sampling refinement (stage 4) keeps the
project's established discipline of changing one variable at a time on
Kuhn/Leduc before introducing the next, and matches the actual dependency:
`solver/deep/`'s SD-CFR target (from the 2026-07-06 entry) is unaffected by
this insertion either way, so no other part of the scaffold changes.

**Carried forward:** survey-log's 2026-07-07 entry flagged two open
threads. (1) DCFR and LCFR — named in the Farina et al. paper as baselines
predictive RM+ beats, but neither is yet indexed in `papers.md`; this does
not block the decision above (predictive RM+ vs. plain CFR+ is already
well-grounded), but a future survey pass should still index them for a
complete picture of what's being compared against. (2) The paper explaining
and normal-form-background concept entries (2026-07-07) carry no actionable
thread of their own — both were direct answers to user questions, not
open research gaps.

**Stall check:** the 3 entries immediately before this one (2026-07-07
concept: full paper explanation; 2026-07-07 concept: normal-form
background; 2026-07-07 survey: Blackwell approachability) were all
survey/explain-type activity with zero scaffold decisions among them —
by the letter of the check, that is a stall, even though the prior
scaffold entry was only one day earlier: three more log entries
accumulated after it without another scaffold pass. This entry ends that
window with a concrete structural change (a new, specifically-placed
`solver/cfr/` stage). Project is not stalled as of this run.

## 2026-07-29: stage 1 implemented: `solver/games/kuhn.py` + `solver/cfr/vanilla.py`

**Decision:** no layout change from the 2026-07-07 entry. This entry
records that the first two build-order items in that plan (Kuhn poker's
game tree and vanilla, chance-sampled, CFR) are now implemented and
verified, closing the gap between the scaffold's plan and actual code for
the first time since the project started.

`solver/games/kuhn.py` implements the extensive-form tree exactly as
scoped: `current_player`, `is_terminal`, `legal_actions`, `payoff` (all
five terminal histories: `pp`, `pbp`, `pbb`, `bp`, `bb`), and `deal`.
`solver/cfr/vanilla.py` implements Algorithm 1 from Neller & Lanctot 2013
(`papers.md`): regret matching (`get_strategy`), the recursive
counterfactual-regret tree walk (`cfr`), and the training loop (`train`)
that deals a fresh random hand each iteration and accumulates regret and
average strategy per information set.

Built test-first throughout (`test/test_kuhn.py`, `test/test_vanilla_cfr.py`).
Verification followed the 2026-07-05 entry's stated plan of hand-checking the
converged strategy against Kuhn poker's known closed-form equilibrium,
using three independent, high-confidence properties rather than the
mixed-strategy equilibrium's exact probabilities (those depend on a free
parameter alpha and weren't worth trusting from memory over a verified
source): average game value to player 0 converges to the textbook -1/18
(observed -0.0511 after 50,000 iterations, seeded, tolerance 0.01); the
worst card (J) converges to never calling a bet, and the best card (K) to
always calling a bet, both of which follow from strict/weak dominance
independent of alpha and were observed converging to within 0.0003 of
their limiting 0/1 values.

**Carried forward:** the 2026-07-07 entry's build order continues
unchanged. Next is `cfr_plus.py` (Tammelin 2014's regret floor and
iteration weighting), verified by confirming faster convergence than
`vanilla.py` on the same Kuhn setup rather than by re-deriving correctness.
The DCFR/LCFR indexing gap (open since 2026-07-07) remains open and
non-blocking. Leduc hold'em (`solver/games/leduc.py`) remains the
next-game target once all four `solver/cfr/` stages are verified on Kuhn,
per the 2026-07-05 entry's rationale.

**Stall check:** checking survey-log and scaffold-log jointly, the
last 3 entries before this one (2026-07-07 CFR pseudocode survey;
2026-07-07 TR07-14 dead-link survey; 2026-07-07 predictive-RM+ scaffold
entry) had one scaffold decision among them, so this wasn't a stall by the
letter of the check even before this entry. This entry itself is the
strongest possible non-stall signal available: the plan turned into
running, tested code for the first time. Project is not stalled as of
this run.

## 2026-07-29: stage 3 implemented: solver/cfr/predictive_cfr_plus.py, plus a new exploitability.py

**Decision:** no layout change from the 2026-07-07 build order. Records
that predictive RM+ (Farina, Kroer, Sandholm 2020), stage 3 of
`solver/cfr/`, is implemented, test-first, on top of `cfr_plus.py`: before
computing each iteration's strategy, cumulative regret is temporarily
biased by a prediction of this iteration's per-action regret (taken to be
the actual per-action regret observed the last time that information set
was visited), then the persisted regret is updated afterward using the
real outcome exactly as in plain CFR+, so a wrong prediction cannot
corrupt the running total. Deliberately not implemented: the paper's full
benchmark algorithm, "PCFR+," additionally uses alternating updates and
quadratic averaging; this module changes only the one variable (the
prediction) relative to `cfr_plus.py`, licensed by the paper's own
appendix finding that linear and quadratic averaging perform similarly.

**New module: `solver/cfr/exploitability.py`.** The correctness/speed
verification approach used for `cfr_plus.py` (a "dominance strategy
error" proxy summing distance from four dominance-clear information sets)
turned out not to discriminate between `cfr_plus.py` and
`predictive_cfr_plus.py`: both already drive those four information sets
to their limits almost immediately, so the proxy was measuring a part of
the game with no remaining room to show a difference. This module computes
actual exploitability (Nash gap): for each player, the best response value
achievable against the other's fixed average strategy, tracking a proper
Bayesian belief over the opponent's hidden card (an earlier, buggier
attempt let the best-responder see the opponent's exact card at every
node, which inflated the computed value well past what any legal strategy
could achieve; caught by checking the result against the already-verified
-1/18 anchor rather than trusting the first number produced). This is the
same "Nash gap" metric the Farina et al. paper itself plots, and is a more
sensitive, more standard verification tool than the dominance-error proxy
for future stages too.

**Empirical finding worth recording:** the paper reports predictive RM+
beating CFR+ on Kuhn poker by orders of magnitude, but that is almost
certainly measured under exact (full-tree) traversal. Under this project's
chance-sampled traversal, any given information set is visited on only a
fraction of iterations, so the prediction ("this looks like last time this
info set was visited") is often several iterations stale. Measured
directly: a single training run's exploitability is not reliably lower
than `cfr_plus.py`'s (close to a coin flip at a fixed iteration budget
across seeds), but averaged over many seeds there is a real, modest,
consistent edge that grows with the iteration budget. The verification
test therefore compares average exploitability across 30 seeds rather than
a single seed, and the module docstring records this finding rather than
overstating the paper's benchmark result as if it applied unchanged here.

**Carried forward:** next is `mccfr.py` (Lanctot et al. 2009), the fourth
and final planned `solver/cfr/` stage on Kuhn poker, after which Leduc
hold'em is the next-game target per the 2026-07-05 entry's rationale. The
DCFR/LCFR indexing gap (open since 2026-07-07) remains open and
non-blocking; the paper read this run adds one more reason to eventually
index DCFR specifically, since Farina et al. found it beats predictive
RM+ on poker games deeper than Kuhn.

**Stall check:** the entry immediately before this one was itself a
scaffold entry (stage 2, `cfr_plus.py`) with concept-log activity in
between (the base-CFR deep dive and this stage's paper read), so this
isn't a stall by the letter of the check. Project is not stalled as of
this run.

## 2026-07-30: stage 4 implemented: solver/cfr/mccfr.py (external-sampling MCCFR)

**Decision:** no layout change from the 2026-07-07 build order. Records
that external-sampling MCCFR (Lanctot, Waugh, Zinkevich, Bowling 2009),
stage 4 and the last planned `solver/cfr/` stage on Kuhn poker, is
implemented, test-first. Read the full paper first, the same discipline
used for stages 2 and 3, and it changed the implementation shape in a way
neither of those two did: every earlier stage sampled only chance and
still fully explored both players' decision trees every iteration;
external sampling designates one "traversing" player per traversal, fully
explores that player's own decisions, but samples the opponent's actions
(and chance) down to a single path. This is not an optional simplification
layered on the same update rule the way `cfr_plus.py`'s and
`predictive_cfr_plus.py`'s deviations from their papers' exact traversal
structure were: which player's actions get sampled versus explored in full
is what the algorithm *is*, so a training iteration here genuinely runs
two partial traversals (one per player) rather than one full one, and
that structural difference was kept rather than adapted away.

**Grounding gap, honestly recorded:** the paper's own regret formula for
the traversing player (its Equation 11) has no explicit opponent-reach
multiplier, unlike every earlier stage's regret update, justified by the
paper's Lemma 1 (sampled counterfactual value equals true counterfactual
value on expectation, so sampling frequency substitutes for explicit
reach-probability weighting). But the paper explicitly defers full
implementation detail, including exactly how the average strategy should
be accumulated during external sampling, to its associated technical
report (TR09-15), checked this run and found unreachable (`papers.md`):
both the `cs.ualberta.ca` URL and its `ualberta.ca` redirect target return
HTTP 403, the same institutional-migration pattern already hit with the
2007 paper's TR07-14. The plain, unweighted strategy-sum accumulation used
here at each visited opponent information set is the standard
interpretation found throughout later MCCFR literature and open
implementations, not something the NeurIPS paper states verbatim itself.

**Verification:** correctness checks (game value near -1/18, dominance at
the K/J info sets) pass with wider tolerances than earlier stages (abs
0.02 vs 0.01, and 200,000 iterations instead of 50,000), reflecting that
sampling is expected to need more iterations for the same tightness per
the paper's own Theorem 4. Exploitability at 200,000 iterations (0.0013)
lands in the same range as the other three stages at similar budgets, not
tested against a formal per-iteration-cost speed claim this run since that
would require an actual node-touched or wall-clock comparison rather than
an iteration-count comparison, the fair unit given each stage now costs a
different amount per iteration.

**Carried forward:** this closes out all four planned `solver/cfr/` stages
on Kuhn poker (vanilla, CFR+, predictive RM+, MCCFR). Per the 2026-07-05
entry's rationale, Leduc hold'em (`solver/games/leduc.py`) is now the
next-game target: it adds a second betting round and public and private
cards, forcing the information-set representation to generalize, without
yet requiring the card/action abstraction real hold'em needs. The
DCFR/LCFR indexing gap (open since 2026-07-07) remains open and
non-blocking.

**Stall check:** the entry immediately before this one was itself a
scaffold entry (stage 3, `predictive_cfr_plus.py`), so this isn't a stall
by the letter of the check. Project is not stalled as of this run.

## 2026-07-30 — nodes-touched instrumentation and finding: MCCFR is not cheaper per iteration on Kuhn poker

**Decision:** the prior entry flagged that MCCFR's per-iteration-cost claim
had not actually been measured, only assumed by iteration-count analogy
with the other three stages. Closed that gap directly: added an optional
`node_counter` parameter (a mutable `[0]` list, incremented once per
recursive call) to every stage's per-node function and `train()`, so
computational cost can be measured as nodes touched rather than inferred
from iteration count. Extended `solver/webapp.py`'s convergence
measurement (`compute_convergence_series`) to capture both exploitability
and nodes touched at each checkpoint, and generalized
`render_convergence_chart` to plot either axis (it previously assumed the
x-axis was always the shared, discrete `CONVERGENCE_CHECKPOINTS` list;
now axis bounds and ticks are derived from whichever data series is
passed in, since nodes touched differs per algorithm and per seed). The
Kuhn poker page now shows two convergence charts, "By iterations" and "By
nodes touched," under the existing Convergence section.

**Finding:** the full-traversal stages (vanilla, CFR+, predictive RM+)
touch exactly 9 nodes per iteration on Kuhn poker, the whole tree for one
dealt hand, confirmed via exact-count tests. MCCFR touches more, not
fewer: roughly 10.6 nodes per iteration on average (bounded 10-14 by
construction, since each of its two per-iteration traversals visits 5 to
7 nodes depending on which branches sampling reaches), confirmed via
`test/test_mccfr.py`'s `TestNodeCounter` and reproduced again at larger
scale while building the chart (200,000-iteration runs land at 10.6
nodes/iteration on average across seeds). This directly contradicts the
naive framing given verbally earlier in this project's development (that
a nodes-touched chart would show MCCFR pulling ahead): the paper's claim
is an asymptotic one, sampling cost growing roughly with the square root
of the tree's size against full traversal's linear growth, and Kuhn
poker's 9-node tree is far too small for that asymptotic gap to outweigh
the fixed overhead of running two partial traversals per iteration
instead of one full traversal. The MCCFR module's "How it works" panel
and the new chart's caption on the webapp were both updated to state this
measured result plainly rather than assert the paper's claim
unqualified.

**Carried forward:** this does not change the case for MCCFR in general,
only the honest read of it on a game this small; Leduc hold'em's larger
tree (still the next planned stage, unstarted) would be a natural place
to check whether the asymptotic advantage actually shows up once the
tree is bigger. The DCFR/LCFR indexing gap (open since 2026-07-07)
remains open and non-blocking.

**Stall check:** the entry immediately before this one was itself a
scaffold entry (stage 4, `mccfr.py`), so this isn't a stall by the letter
of the check. Project is not stalled as of this run.

## 2026-07-30 — MCCFR removed from the Kuhn poker page

**Decision:** given the prior entry's finding (MCCFR touches more nodes
per iteration than the other three stages on Kuhn poker, not fewer),
MCCFR's tab, strategy panel, how-it-works panel, references panel, and
convergence-chart series were removed from `solver/webapp.py`'s Kuhn
poker page. The page now shows vanilla CFR, CFR+, and predictive RM+
only. This also removed the nodes-touched convergence chart added in the
prior entry: with MCCFR gone, the three remaining stages all touch
exactly 9 nodes per iteration, so a nodes-touched chart would just be the
iterations chart rescaled, not new information.

**Carried forward:** `solver/cfr/mccfr.py` and `test/test_mccfr.py` are
unchanged and still pass; this is a presentation decision, not a
correctness one. MCCFR is real, tested, and grounded in its paper, just
not shown on a game too small to demonstrate its advantage. Leduc
hold'em's larger tree (still the next planned stage, unstarted) remains
the natural place to check whether MCCFR earns a spot on that page.

**Stall check:** the entry immediately before this one was itself a
scaffold entry (nodes-touched instrumentation), so this isn't a stall by
the letter of the check. Project is not stalled as of this run.

## 2026-07-30 — known closed-form equilibrium added as a fourth tab

**Decision:** added `EQUILIBRIUM_STRATEGY` to `solver/games/kuhn.py`, Kuhn's
1950 closed-form Nash equilibrium (a one-parameter family for the
first-to-act player; alpha = 1/6 was picked as a representative interior
point rather than a boundary). The exact formula was not recalled from
training data: it was fetched from Wikipedia's Kuhn poker article (Kuhn
1950 itself remains unavailable, same gap as the existing -1/18 citation),
added as a new row in `research/papers.md`, and independently verified
rather than trusted on citation alone: `test/test_kuhn.py` checks the
resulting strategy has zero exploitability (`solver/cfr/exploitability.py`)
and a brute-force game value of exactly -1/18. `solver/webapp.py` now shows
it as a fourth "Equilibrium" tab alongside CFR, CFR+, and predictive RM+,
with its own short how-it-works note (it's a formula, not something
trained) and its own references panel. It deliberately isn't wired into
the "Play a hand" opponent switcher or the convergence chart: there's no
bot to play against and nothing that trains over iterations.

**Carried forward:** none of this touches the trained algorithms or their
tests; it's an additional reference strategy for visual comparison.

**Stall check:** the entry immediately before this one was itself a
scaffold entry (MCCFR removed from the page), so this isn't a stall by the
letter of the check. Project is not stalled as of this run.

## 2026-08-23 — Leduc hold'em implemented; the four stages parameterized over a game protocol

**Decision:** the stage named as next in the 2026-07-05 entry is built.
`solver/games/leduc.py` implements Leduc hold'em, and the four verified
`solver/cfr/` stages plus `exploitability.py` now take the game module as a
parameter, so one implementation of each algorithm runs on both games. The
approved design is `docs/superpowers/specs/2026-08-07-leduc-holdem-design.md`.

Duplicating the CFR modules per game was considered and rejected there. It
would have delivered a solved Leduc while skipping the information-set
generalization that the 2026-07-05 entry names as the whole reason for
choosing Leduc: it "adds a second betting round and public and private
cards, which forces the information-set representation to generalize,
without yet requiring the abstraction techniques real hold'em needs."

**The protocol.** Both game modules expose `deal`, `current_player`,
`is_terminal`, `legal_actions`, `payoff` and `info_set`, plus `deals()` for
the exact enumeration exploitability needs. Two parts became load-bearing
for the first time. `legal_actions` had no caller while both Kuhn actions
were always legal; regret and strategy-sum arrays are now sized to it at the
information set where they are created, which is sound because the betting
history is part of the information set, so the legal action set cannot vary
between visits (asserted as a test rather than left as a comment).
`info_set` moved into the game module, since `cards[player] + history` is a
Kuhn-specific formula with nowhere to put a public card.

**Two deviations from the approved design, both recorded rather than
quietly taken.** First, `/` marks the public-card reveal in the rendered
information set but is not part of the history: the protocol has no
transition function, so the tree walk can only build successors as
`history + action`, which cannot insert a separator when round one closes.
Round boundaries are recoverable from the action sequence without
ambiguity. The alternative was a seventh protocol function. Second, the
design deferred re-measuring MCCFR on the larger tree to a stage of its
own; the node counter already existed, so the measurement came for free and
is reported below.

**The sign fix.** The `-cfr(...)` negation on recursion is gone from
vanilla, CFR+ and predictive RM+. It assumes the players strictly
alternate, which Leduc's round boundary breaks: the player who closes round
one also acts first in round two. Every recursion now returns utility to
player 0 and each node signs its own regret. MCCFR needed no change, since
it already resolves the sign once at the terminal against the traversing
player. Because this touches the innermost update of three separately
verified algorithms, each carries a seeded Kuhn regression test asserting
bit-identical output against a baseline captured before the change, and two
Leduc nodes computed by hand pin the regret sign directly. All three checks
fail when the fix is reverted, which was confirmed by mutation rather than
assumed.

**Exploitability's public-card split** turned out not to need a
game-specific case. Beliefs cover everything dealt that the responder
cannot see, and at each of the responder's decision nodes they are grouped
by the responder's own information set before maximizing. In round one the
public card is not in that information set, so all beliefs form one group;
in round two it is, so they split into one group per public card. Kuhn is
the case where the grouping never splits. Mutating the grouping to let the
responder peek, either at the whole deal or only at the public card in
round one, is caught by the test that exploitability keeps falling with the
training budget.

**Verification, in place of the closed-form anchor Leduc does not have.**
Four separately implemented algorithms, two of which traverse the tree
differently, at 20k iterations across seeds 0-2 (twelve runs): exploitability
0.063 to 0.076, game value -0.081 to -0.097. At 50k: game value -0.086 to
-0.095. For one algorithm across budgets, exploitability falls 0.420 at 500
iterations, 0.139 at 5k, 0.045 at 50k, 0.025 at 200k. Any one of these runs
alone would prove nothing; the agreement is the evidence.

**Two findings that contradict expectation, both measured:**

MCCFR is cheaper per iteration here, reversing the Kuhn result. It touches
36 nodes per iteration against 85 for the three full-traversal algorithms,
where on Kuhn it touched more (2026-07-30 entry, which is what got it
removed from the demo page). At 50k iterations its exploitability, 0.036 to
0.057, overlaps the full-traversal algorithms while touching 1.8M nodes
against their 4.25M. Leduc is where the sampling advantage appears, exactly
as that entry predicted it would.

CFR+ and predictive RM+ are *not* ahead of vanilla CFR on Leduc at these
budgets, which is the reverse of the Kuhn ordering that motivated adding
them. At 50k, vanilla measures 0.034 to 0.037 while CFR+ measures 0.043 to
0.045 and predictive RM+ 0.044 to 0.046, consistently across all three
seeds. No cause is claimed here. The obvious suspect is that both use
linear averaging with weight equal to the iteration index, which under
chance sampling weights whichever hands happened to be dealt late, and
Leduc's tree is large enough for that to matter where Kuhn's was not. That
is a hypothesis, not a result, and testing it is a stage of its own.

**Carried forward:** the DCFR and LCFR indexing gap in `papers.md`, open
since 2026-07-07 and named as baselines in Farina et al. 2020, remains open
and non-blocking. The Kuhn page's text cleanup, and a Leduc page (its 288
information sets do not fit the Kuhn page's per-information-set meter grid,
so it needs a genuine visual rethink rather than a copy), both remain
unstarted.

**New next action:** nothing was fetched this run, so `papers.md` gained no
row. The Leduc rules variant here comes from the approved design spec, not
from a source verified in this session, and no published Leduc game value
was consulted or compared against. The -0.09 above is this implementation's
own measurement and nothing more. Fetching a primary Leduc source would
turn the four-way agreement into a genuine external check, and is the
natural next survey target alongside DCFR/LCFR.

**Stall check:** the last three entries across all logs are 2026-07-30
(scaffold, equilibrium tab), 2026-08-02 (concepts, Kuhn equilibrium
derivation) and 2026-08-02 (concepts, correction to it). The most recent of
the three is not a scaffold entry, but this entry is itself a concrete
structural decision carried all the way to working code, so the project is
not stalled as of this run.
