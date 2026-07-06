# Poker CFR research workflow — design

**Status:** approved, not yet implemented
**Date:** 2026-07-05
**Repo:** `~/Poker`
**Related:** `~/PersonalOS/projects/2026-poker-solver-cfr.md` (the project this workflow serves — not modified by this design; stays a manually-updated tracking file)

## Purpose

The CFR poker solver project's first concrete step is research: survey the counterfactual regret minimization literature, understand the core concepts well enough to explain them, and figure out why toy games like Kuhn poker and Leduc hold'em are a reasonable starting point before real no-limit hold'em.

This spec defines a reliable, on-demand, repeatable workflow for doing that research, living entirely inside the Poker repo. "Reliable" here means two specific things:

1. No hallucinated papers or claims — every citation is backed by something actually fetched in that session, not recalled from training data.
2. No silent stalling — every run leaves a concrete trace and a next action, so the project doesn't drift indefinitely in "just reading papers" mode (the failure mode the project file already names as most likely).

## Non-goals

- Not a scheduled/cron job. Invoked on demand, by hand, whenever the user wants another research pass.
- Not a headless script — implemented as Claude Code skills (SKILL.md instruction files), so "error handling" means agent instructions for empty/failed results, not exception-handling code.
- Does not write to or sync with PersonalOS. The project file at `~/PersonalOS/projects/2026-poker-solver-cfr.md` is a manual touchpoint the user updates themselves.

## Directory layout

```
Poker/
  research/
    papers.md          — annotated bibliography index: title, authors, year, URL,
                          local path into papers/, 1-2 line claim tied to the fetched text
    papers/
      2007-zinkevich-regret-minimization-in-games.pdf
      2015-bowling-heads-up-limit-holdem-solved.pdf
      2019-brown-superhuman-ai-multiplayer-poker.pdf
      ...
    survey-log.md       — dated entries, one per research-survey run
    concepts-log.md     — dated entries, one per research-explain run
    scaffold-log.md      — dated entries, one per research-scaffold run
  .claude/skills/
    research-survey/SKILL.md
    research-explain/SKILL.md
    research-scaffold/SKILL.md
```

Paper filename convention: `YYYY-firstauthor-short-slug.pdf`, matched 1:1 to a row in `papers.md`. When a paper is paywalled and no PDF is fetchable, the row is still added to `papers.md` but marked `unverified — abstract only`, with whatever was actually confirmed (title/venue/year, abstract page if fetchable) — never a fabricated PDF.

## Components

### `research-survey` (optional topic argument)

Usage: `research-survey` (general sweep) or `research-survey CFR+` (focused).

- WebSearch for candidate papers (arxiv, ACM/AAAI proceedings, etc.), then WebFetch each candidate to confirm it's real and pull the actual claim being recorded. Never lists a paper from memory alone.
- Downloads the PDF where fetchable into `research/papers/`; falls back to abstract-only + `unverified` flag when it isn't.
- Dedupes against existing `papers.md` rows before adding a new one.
- Appends a dated entry to `survey-log.md`: what was covered, what's new since the last run, one concrete next action.
- Stall check: reviews the last 3 entries across all three logs. If nothing but survey/explain activity shows up with no scaffold decision advancing, the entry says so explicitly.

### `research-explain <topic>`

Usage: `research-explain regret matching`, `research-explain CFR+`, etc.

- Explains a CFR concept on demand, grounded in sources already in `papers.md`. If the topic isn't covered yet, fetches a new source using the same verify-then-save mechanism as `research-survey` before explaining.
- Appends a dated entry to `concepts-log.md`: the concept, the explanation, and which paper(s) it's grounded in.

### `research-scaffold`

Usage: `research-scaffold`.

- Reads across `papers.md`, `concepts-log.md`, and prior `scaffold-log.md` entries.
- Proposes or updates concrete scaffolding ideas: module/directory layout for the solver, and specifically the rationale for starting with Kuhn/Leduc hold'em before real no-limit hold'em.
- Appends a dated entry to `scaffold-log.md`, explicitly carrying forward any unresolved "next action" from the latest `survey-log.md`/`concepts-log.md` entries so decisions don't silently drop prior threads.
- Runs the same stall check: if 3+ prior runs across the logs never converged on a scaffold decision, it says so.

## Data flow & error handling

- Every run of any skill is append-only — no log file is ever edited/rewritten in place, so history stays a plain diffable record (git handles versioning on top of that).
- `papers.md` is the one file updated in place (a row can gain a local PDF path or have its `unverified` flag cleared on a later run); everything else only appends.
- Verification failure modes are handled explicitly rather than silently skipped:
  - WebSearch returns nothing relevant → the survey entry says so plainly ("no new results this run") rather than padding with weak matches.
  - A paper is found but not fetchable (paywall, dead link) → row added to `papers.md` marked `unverified — abstract only`, with whatever was actually confirmed and no fabricated PDF.
  - WebFetch/download fails outright → the skill reports the failure in the log entry rather than pretending the paper was reviewed.

## Testing / validation

No code to unit-test — these are SKILL.md instruction files. Validation is a dry run of each skill after writing it:

1. Invoke `research-survey` for real. Confirm it produces at least one genuinely fetched and verified paper (or correctly reports zero), a PDF lands in `research/papers/`, and `survey-log.md` / `papers.md` update as designed.
2. Invoke `research-explain` on a concept covered by that paper. Confirm it grounds the explanation in `papers.md` rather than free-floating.
3. Invoke `research-scaffold`. Confirm it reads the prior two logs and produces a concrete, non-generic scaffold proposal referencing them.

## Open questions

None outstanding — all resolved during design:

- Cadence: on-demand, repeatable, not scheduled.
- Scope: modular stages (survey / explain / scaffold), not one monolithic command.
- Reliability: guards against both hallucinated citations and silent stalling.
- Invocation: project-scoped Claude Code skills under `.claude/skills/`.
- Persistence: one running log per stage, appended; papers stored as real source files under `research/papers/`, indexed by `papers.md`.
- Cross-repo sync: none — PersonalOS stays manually updated.
