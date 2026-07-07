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
