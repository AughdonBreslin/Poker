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
