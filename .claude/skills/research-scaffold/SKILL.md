---
name: research-scaffold
description: Use when proposing or updating concrete solver-scaffolding decisions (module layout, Kuhn/Leduc vs. real hold'em scoping) for the Poker repo's CFR research project, based on what survey and explain runs have already established.
---

# research-scaffold

## Overview

Reads across everything the survey and explain runs have produced and turns
it into a concrete scaffolding decision: module/directory layout for the
solver, and specifically the rationale for starting with a toy game (Kuhn
poker, Leduc hold'em) before real no-limit hold'em. Records the decision in
`research/scaffold-log.md`.

Usage: `research-scaffold` (no arguments).

## Procedure

1. Read `research/papers.md`, `research/concepts-log.md`, and every prior
   entry in `research/scaffold-log.md`.
2. Read the latest entries in `survey-log.md` and `concepts-log.md`
   specifically for any "next action" that hasn't been picked up yet —
   carry it forward explicitly in this entry rather than letting it drop.
3. Propose or update a concrete scaffold: directory/module layout for the
   solver, and the specific reasoning (tied to papers/concepts already
   logged) for why the current toy-game scope is or isn't still the right
   starting point. A vague "continue researching" is not a scaffold
   decision — it has to be a specific structural or scoping choice, even a
   small one, or the entry must say plainly that nothing new was decided
   and why.
4. Run the same stall check as `research-survey`: if the last 3 entries
   across all three logs never converged on a scaffold decision, say so
   explicitly in this entry — this is the exact failure mode ("stays in
   reading-papers mode indefinitely") this workflow exists to catch.
5. Append one dated entry to `scaffold-log.md` (append only — never edit a
   past entry): the decision (or explicit non-decision), which papers/
   concepts it draws on, carried-forward next actions from step 2, and the
   stall-check result.

## Common mistakes

| Mistake | Fix |
|---|---|
| Proposing a scaffold without citing which papers/concepts justify it | Every structural choice should trace back to a `papers.md` row or `concepts-log.md` entry, not general solver knowledge. |
| Writing "next step: keep researching" as the decision | That's not a scaffold decision. Either commit to a concrete structural/scoping choice or explicitly say none was reached and why. |
| Dropping an unresolved next-action from the last survey/explain entry | Step 2 exists specifically so open threads carry forward instead of silently disappearing. |
| Skipping the stall check because this run feels productive | Check the last 3 entries across all logs regardless — that's the only way to catch a stall from the inside. |
