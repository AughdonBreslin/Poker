# Poker

A Python poker toolkit with three parts: a hand-evaluation/equity library, a
terminal-based heads-up multiplayer server and client, and an in-progress
counterfactual regret minimization (CFR) solver research project.

## Layout

```
src/        Core engine: Card/Deck/Hand/Board/Table, hand evaluator,
            equity calculator, preflop equity lookup table builder.
Server/     TCP server + terminal client for heads-up (2-player) no-limit
            hold'em: betting engine, reconnect/sit-out handling, persistent
            account balances, JSONL hand history.
test/       pytest suite (unit + integration).
solver/     CFR solver: the games (Kuhn poker, Leduc hold'em), four CFR
            variants that run on either of them, an exploitability metric,
            and a localhost demo page.
research/   CFR solver research: annotated bibliography (papers.md),
            downloaded source PDFs, and dated logs from the
            research-survey / research-explain / research-scaffold workflow.
docs/       Design specs and implementation plans.
```

## Setup

Requires Python 3.10+. Install dependencies:

```
pip install -r requirements.txt
```

## Running the tests

```
pytest
```

`pytest.ini` sets `testpaths = test` and adds `src` and `Server` to
`pythonpath`, so tests import project modules directly.

## Playing heads-up multiplayer poker

Start the server:

```
python Server/server.py [--host 0.0.0.0] [--port 12345] [--stack 100] [--sb 0.5] [--bb 1] [--sitout-duration 300] [--data-dir ../data]
```

Connect with the terminal client (run once per player):

```
python Server/client.py <username> [host] [port]
```

The server handles reconnects, voluntary sit-out/sit-in with rebuy, and
persists each player's balance across sessions in `--data-dir`. See
`docs/notes.md` for a walkthrough of the server's state machine.

## Preflop equity lookup table

`src/preflop_equity.py` builds a suit-isomorphic canonical lookup table of
preflop matchup equities. Rebuild it with:

```
python run_build.py
```

This writes/refreshes `preflop_equity_2p.pkl`, checkpointing atomically so a
crash mid-build can't corrupt the file.

## CFR solver research

`research/` is a running, on-demand research log for a separate goal:
understanding counterfactual regret minimization well enough to design and
build a poker solver, starting from a small hand-verifiable toy game (Kuhn
poker) before scaling toward real hold'em. It's driven by three
project-scoped Claude Code skills:

- `research-survey [topic]` — finds and verifies CFR/poker-solver papers,
  logging them to `research/papers.md` and `research/survey-log.md`.
- `research-explain <topic>` — explains a CFR concept grounded in an
  indexed paper, logged to `research/concepts-log.md`.
- `research-scaffold` — turns the accumulated papers/concepts into a
  concrete solver module layout and scoping decision, logged to
  `research/scaffold-log.md`.

See `docs/superpowers/specs/2026-07-05-poker-research-workflow-design.md`
for the full design, and `research/papers.md` for the current bibliography.

## CFR solver

`solver/` is what the research above has been building toward.

`solver/games/` holds the two games, both exposing the same six functions
(`deal`, `current_player`, `is_terminal`, `legal_actions`, `payoff`,
`info_set`) plus `deals()` for exact enumeration:

- `kuhn.py` — Kuhn poker, 12 information sets, with the closed-form 1950
  Nash equilibrium to check the solvers against.
- `leduc.py` — Leduc hold'em, 288 information sets, adding a second betting
  round and a public card.

`solver/cfr/` holds four algorithms, each taking the game module as its
first argument so one implementation runs on both games:

- `vanilla.py` — chance-sampled CFR (Neller & Lanctot 2013, Algorithm 1).
- `cfr_plus.py` — CFR+ (Tammelin 2014): regret-matching+ and weighted
  averaging.
- `predictive_cfr_plus.py` — predictive RM+ (Farina, Kroer, Sandholm 2020).
- `mccfr.py` — external-sampling MCCFR (Lanctot et al. 2009).

`solver/cfr/exploitability.py` measures the Nash gap of a trained strategy,
and `profile_value()` gives the game value of a strategy pair. Both are
exact, enumerating every deal rather than sampling.

Train from Python:

```python
import random
from solver.cfr.cfr_plus import train
from solver.cfr.exploitability import exploitability, profile_value
from solver.games import leduc

_, strategy = train(leduc, iterations=50000, rng=random.Random(0))
print(exploitability(leduc, strategy), profile_value(leduc, strategy))
```

Or run the demo site, which trains at startup (a few minutes) and serves two
pages on http://localhost:8081:

```
python solver/webapp.py
```

- Kuhn poker: the three full-traversal algorithms compared against the
  closed-form equilibrium, plus a hand you can play against any of them.
- Leduc hold'em: all four algorithms, every one of the 288 information sets
  drawn at once, the trained game value checked against the published
  equilibrium value, and a hand you can play against any of the four.
