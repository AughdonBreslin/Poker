# Survey log

Append-only. One entry per `research-survey` run. Never edit or delete a
past entry — corrections go in a new entry.

## 2026-07-05 — general sweep (dry-run validation of the skill itself)

Covered the foundational CFR lineage named in the project's first concrete
step: the original CFR paper, CFR+, the heads-up-limit-solved result, and
one multiplayer superhuman result.

Papers added this run (all WebFetched, PDFs downloaded to `research/papers/`):

- Zinkevich et al. 2007 — introduces CFR itself.
- Tammelin 2014 — CFR+, the order-of-magnitude speedup.
- Bowling et al. 2015 — heads-up limit hold'em solved via CFR+.
- Brown & Sandholm 2019 — Pluribus, multiplayer no-limit superhuman result.

Not yet covered (next action): Monte Carlo CFR (Lanctot et al. 2009),
Libratus (heads-up no-limit, Brown & Sandholm 2018), DeepStack (Moravčík et
al. 2017), and Deep CFR (Brown et al. 2019) — the sampling-based and
function-approximation variants that matter most for scaling beyond toy
games. Next `research-survey` run should target those.

Stall check: this is the first entry in every log, so there's no 3-entry
history yet to check for a stall. Not applicable this run.

## 2026-07-06 — focused sweep: Monte Carlo CFR, Libratus, DeepStack, Deep CFR

Covered exactly the four papers flagged as unread in the previous entry's
next action.

Papers added this run (all WebFetched; two of the four fetches initially
returned a mismatched/garbled summary from the fetch tool's own
summarizer — verified against the raw PDF bytes directly, via a small
script extracting the PDF's actual text-show operators, before trusting
either the title or the claim):

- Lanctot, Waugh, Zinkevich, Bowling 2009 — Monte Carlo CFR (MCCFR):
  sample-based CFR variants with the same expected regret update as CFR,
  trading more iterations for much lower per-iteration cost. The first
  WebFetch of this one returned "Hart & Mas-Colell" as the author — wrong;
  raw-text extraction confirmed the actual PDF is the correct MCCFR paper.
- Brown & Sandholm 2018 — Libratus: real-time subgame re-solving plus a
  precomputed blueprint, beat four professionals over 120,000 hands of
  heads-up no-limit hold'em.
- Moravčík et al. 2017 — DeepStack: recursive re-solving with a
  deep-learned value function, no abstraction, beat professionals with
  statistical significance over 44,000 hands.
- Brown, Lerer, Gross, Sandholm 2019 — Deep CFR: first non-tabular CFR
  variant to succeed in large imperfect-information games.

Not yet covered (next action): none of the papers named in the original
project scoping remain unread. Next survey pass should look for what cites
or extends Deep CFR / MCCFR toward the sampling + function-approximation
combination the solver will eventually need past Leduc scale, since that
combination (not covered by any single paper indexed so far) is the actual
gap once the toy-game work is done.

Stall check: reviewing the last 3 entries before this one (2026-07-05
scaffold entry, 2026-07-05 counterfactual-regret concept entry, 2026-07-06
"Multi-Nodal Regret Minimization" not-found concept entry) — one of the
three is a real scaffold decision, so this isn't a stall by the letter of
the check. But all the literature named in the original project scoping is
now read without a second scaffold pass since the first one — the natural
next step is re-running research-scaffold to fold these four papers'
sampling/function-approximation implications into the solver plan, not
another survey.

## 2026-07-06 — focused sweep: sampling + function approximation past toy-game scale

Covered the gap named in the previous entry's next action: what combines
MCCFR-style sampling with Deep CFR-style function approximation to scale
past hand-verifiable toy games.

Papers added this run (all WebFetched via arXiv abstract pages, then
cross-checked against the actual downloaded PDF's raw text before trusting
the claim, given the two prior-run misattributions):

- Steinberger 2019 — Single Deep CFR (SD-CFR): drops Deep CFR's separate
  average-strategy network, lowering approximation error and beating Deep
  CFR empirically.
- Steinberger, Lerer, Brown 2020 — DREAM: model-free (no perfect simulator
  needed) regret minimization, state-of-the-art among model-free self-play
  deep RL algorithms on Leduc and Flop hold'em specifically.
- Brown, Bakhtin, Lerer, Gong 2020 — ReBeL: generalizes RL+search to
  imperfect information via belief states, superhuman HUNL with far less
  domain-specific engineering than Libratus/Pluribus.

Not yet covered (next action): none — this closes out the sampling/
function-approximation gap identified last run. No further survey target
is queued.

Stall check: the last 3 entries before this one are now two survey entries
(this run's predecessor, and the four-paper sweep before that) plus one
concept entry (the "Multi-Nodal" negative result) — zero scaffold-log
entries in that window. **This is a stall by the letter of the check**:
three straight survey/explain-type runs with no scaffold decision advancing
since 2026-07-05. Next action should be `research-scaffold`, not another
survey — there is no unread paper left queued to justify another sweep.

## 2026-07-07 — Blackwell's approachability theorem

Covered on user request: the game-theoretic foundation underneath regret
matching itself, prompted by working through the Zinkevich et al. 2007
paper's proof machinery.

Papers added this run (both WebFetched; both verified against the raw PDF
text directly rather than trusting the fetch tool's own summary, since it
could not render either PDF's text and a prior run this project already
caught two summarizer misattributions on unrelated papers):

- Blackwell 1956 — "An Analog of the Minimax Theorem for Vector Payoffs":
  the original approachability result. A set S is approachable if a player
  has a strategy guaranteeing the running average vector payoff converges
  (probability approaching 1) to within any epsilon of S. This is the
  theorem regret matching is built on top of.
- Farina, Kroer, Sandholm 2020 — connects RM/RM+ (the regret-matching
  algorithms CFR actually uses) directly to Blackwell approachability via
  FTRL/OMD, and shows predictive RM+ with CFR converges up to two-plus
  orders of magnitude faster than CFR+/DCFR/LCFR on most poker benchmarks.

Not yet covered (next action): DCFR (Discounted CFR) and LCFR are both
named as baselines the Farina et al. paper beats, but neither is yet
indexed in `papers.md` — they're the natural next survey target if the
project wants the full picture of what predictive RM+ is being compared
against. Predictive RM+ itself is also not yet reflected in the
`solver/cfr/` scaffold sequence (vanilla -> CFR+ -> MCCFR) — that sequence
predates this run's discovery that predictive RM+ beats CFR+ by orders of
magnitude, so the next `research-scaffold` run should decide whether to
insert it.

Stall check: the last 3 entries before this one (2026-07-07 scaffold entry,
and two 2026-07-07 concept entries explaining the Zinkevich paper and
normal-form background) include one real scaffold decision, so this isn't
a stall by the letter of the check. But note for next time: this entry
itself is another survey/explain-type run layered on top of that same
scaffold entry without a new scaffold pass yet — worth folding the
predictive-RM+ next-action above into scaffolding sooner rather than
letting more survey/explain activity stack up first.

## 2026-07-07 — the Zinkevich et al. 2007 full technical report (TR07-14)

Covered on user request: the NeurIPS 2007 paper (already indexed) explicitly
defers the proofs of Theorem 3 and Theorem 4 to "the technical report [9]" —
tracked that report down.

Paper added this run: **unverified — abstract/metadata only**, not a full
verification. Title ("Regret Minimization in Games with Incomplete
Information"), authors (Bowling, Johanson, Zinkevich, Piccione), TR number
(TR07-14), and DOI (10.7939/R3Q23R282) are all confirmed, consistently,
across three independent University of Alberta institutional-repository
metadata pages. But the repository's own PDF bitstream link 404s — checked
through several redirect chains via WebFetch and independently via a direct
`curl` with a browser user-agent, same result both ways. This reads as a
genuine dead link from a repository platform migration (era.library.ualberta.ca
-> ualberta.scholaris.ca), not a paywall or bot-block. No claim is made
about the report's actual proof/pseudocode content, since it was never
actually read — only its existence and bibliographic metadata are
confirmed.

Not yet covered (next action): find a working mirror of TR07-14 (e.g. a
citing paper's appendix, a course's hosted copy, or Wayback Machine capture
of the pre-migration era.library.ualberta.ca URL) if the actual proof of
Theorem 4 / pseudocode is needed later. Not urgent: the scaffold's
`solver/cfr/vanilla.py` plan already treats Theorem 4's *result* (self-play
with the Equation-8 update converges to a Nash equilibrium) as established
via the conference paper and this project's own `research-explain` walk-
through — only the proof mechanics are missing, not the result being relied
upon.

Stall check: the last 3 entries before this one (2026-07-07 scaffold:
insert predictive-RM+ stage; 2026-07-07 survey: Blackwell approachability;
2026-07-07 concept: normal-form background) include one real scaffold
decision, so this isn't a stall by the letter of the check.

## 2026-07-07 — CFR training-loop pseudocode (closing the vanilla.py implementation gap)

Covered on user request, following a readiness check for `solver/cfr/
vanilla.py`: the previous entry found the Zinkevich et al. 2007 technical
report (TR07-14) unreachable, leaving the full CFR training loop (as
opposed to just the regret-matching update rule) ungrounded in any fetched
source. This run closes that gap with a different paper.

Paper added this run (WebFetched; verified directly against the raw PDF
text, consistent with this project's practice after prior fetch-tool
misattributions):

- Neller & Lanctot 2013 — "An Introduction to Counterfactual Regret
  Minimization": a tutorial paper (not the original research, but written
  specifically to teach CFR from scratch) containing **Algorithm 1**, full
  pseudocode for the CFR training loop — recursive tree traversal computing
  counterfactual value per information set, per-player reach probabilities,
  regret accumulation across iterations, and average-strategy computation
  — plus a complete worked example solving **Kuhn poker specifically**
  (Section 3.4, with reference Java code), which is exactly this project's
  chosen first toy game.

Not yet covered (next action): none specific to `vanilla.py` readiness —
this was the last identified gap. A general next survey target remains
open from two entries ago: DCFR and LCFR, named as baselines in the Farina
et al. 2020 paper but not yet indexed.

Stall check: the last 3 entries before this one (2026-07-07 survey: TR07-14
dead link; 2026-07-07 scaffold: insert predictive-RM+ stage; 2026-07-07
survey: Blackwell approachability) include one scaffold decision, so this
isn't a stall by the letter of the check. Practical note: with this run,
`solver/cfr/vanilla.py`'s implementation basis (regret-matching update +
full training-loop pseudocode + Kuhn poker worked example) is now fully
grounded in fetched, verified sources — nothing outstanding blocks starting
that file.


## 2026-08-23 — Leduc hold'em: the primary source, and the published equilibrium value

Topic: the source for the rules variant `solver/games/leduc.py` implements,
and any published game value to check the implementation against. This is
the next action the scaffold entry from earlier today left open, where it
recorded that the rules had come from the approved design spec rather than
a source verified in session, and that no published Leduc value had been
consulted.

**Covered this run.** Three papers fetched and read, not searched and
summarized. Southey et al. 2005 is where Leduc hold'em is introduced, and
its rules paragraph matches `leduc.py` on every point it states: two suits
of three cards, two rounds, one private card each, one board card, a
two-bet maximum, raise amounts of 2 and 4, and 1 in the pot from each
player at the start. Its definition of an information set, "the actions
taken by all players so far, the public cards revealed so far, and the
player's own private cards", is what `info_set()` builds.

Two later papers restate the rules independently, and one of them more
precisely than the original: Schmid et al. 2018 writes the raise cap as "at
most two bet or raise actions per round", which is what `_legal_in_round()`
enforces and what the original's "two-bet maximum" leaves slightly open.
Waugh et al.'s f-regression CFR paper (arXiv 1912.02967) was fetched as a
third corroboration and agrees, but is peripheral to this project and was
not indexed.

**The gap this run closes.** Lanctot et al. 2017 states the exact value:
"The value (i.e., expected winnings for first player under any exact Nash
equilibrium) of two-player Leduc is -0.085606424078", computed by
sequence-form linear programming. That is an external anchor, and it is now
asserted in `test/test_leduc_solver.py`. The bound it is asserted against
needs no tolerance: the equilibrium value and the value of any strategy
pair both lie between that pair's two best-response values, so the gap
between them cannot exceed NashConv.

This matters because four algorithms agreeing proves less than it appears
to. They share a game module, so four implementations resting on one wrong
rule would agree with each other perfectly. Confirmed by mutation: deleting
the showdown pairing rule, which is precisely the rule Southey et al. never
states, fails both anchor tests including the tolerance-free one, while the
agreement tests alone would have passed it.

The anchor is not all-seeing. Setting the round-two bet to 2 instead of 4
produces a value of -0.078, which is within 0.008 of the published number
and inside the NashConv bound, so the anchor sits through it. A dominated-
action test caught that one instead. Worth knowing which check is load
bearing for which kind of error.

**A units correction, recorded before it causes a mistake.** Lanctot et al.
define NashConv as the sum over players of each player's gain from
deviating. `solver/cfr/exploitability.py` averages the two rather than
adding them, so it returns half of NashConv. Any comparison against a
published exploitability figure needs that factor of 2, and figures given
in mbb/g need a further conversion this project has not defined.

**Measured against the anchor.** At 20k iterations all four algorithms land
0.004 to 0.012 from the published value. At 200k, two vanilla seeds give
-0.0891 and -0.0884 against exploitability 0.021 and 0.018, so gaps of
0.0035 and 0.0028, both well inside what their exploitability permits.

**Papers added this run:**

- Southey, Bowling, Larson, Piccione, Burch, Billings, Rayner 2005,
  "Bayes' Bluff: Opponent Modelling in Poker" — verified, PDF downloaded.
- Lanctot, Zambaldi, Gruslys, Lazaridou, Tuyls, Perolat, Silver, Graepel
  2017, "A Unified Game-Theoretic Approach to Multiagent Reinforcement
  Learning" — verified, PDF downloaded.
- Schmid, Burch, Lanctot, Moravcik, Kadlec, Bowling 2018, "Variance
  Reduction in Monte Carlo Counterfactual Regret Minimization (VR-MCCFR)
  for Extensive Form Games using Baselines" — verified, PDF downloaded.

**Next action:** the showdown rule is still unverified against any source.
All three papers describe Leduc's betting structure and none says what
beats what at showdown; the word "pair" appears in none of them. The rule
`leduc.py` implements is now supported by the equilibrium value agreeing,
which is indirect evidence and strong, but a source stating the rule
outright would be better. Southey et al.'s own reference for the game's
specification, or the ualberta Poker Research Group's Leduc description, is
the place to look. The DCFR and LCFR indexing gap, open since 2026-07-07,
was not addressed this run and stays open.

**Stall check:** the last three entries across all logs are 2026-08-02
(concepts, Kuhn equilibrium derivation), 2026-08-02 (concepts, correction
to it) and 2026-08-23 (scaffold, the Leduc stage). The most recent is a
scaffold entry carrying a decision all the way to working code, so this is
not a stall.
