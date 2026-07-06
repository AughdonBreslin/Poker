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
