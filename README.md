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
research/   CFR solver research: annotated bibliography (papers.md),
            downloaded source PDFs, and dated logs from the
            research-survey / research-explain / research-scaffold workflow.
docs/       Design specs and implementation plans.
```

## Setup

Requires Python 3.10+. Install dependencies:

```
pip install treys pandas pytest
```

(`requirements.txt` is currently a placeholder and doesn't pin these yet.)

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
No solver code exists yet — the current state is the research and scaffold
plan only.
