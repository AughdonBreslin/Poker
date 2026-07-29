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
