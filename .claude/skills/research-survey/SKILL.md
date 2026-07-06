---
name: research-survey
description: Use when doing a CFR/poker-solver literature sweep for the Poker repo's research project — general sweep or a focused topic (e.g. "research-survey CFR+"), to find and verify new papers before logging them.
---

# research-survey

## Overview

Finds candidate papers on counterfactual regret minimization (CFR) and poker
solvers, verifies each one is real by actually fetching it (not recalling it
from training data), and records verified results in `research/papers.md`
and `research/survey-log.md`.

Usage: `research-survey` (general sweep) or `research-survey <topic>` (e.g.
`research-survey CFR+`, `research-survey Monte Carlo sampling`).

## Why fetch, not just search

A search-result snippet is not verification. Snippets can be truncated,
mismatched to the wrong paper, or wrong about authorship/year. Before a
paper goes in `papers.md`, WebFetch its actual page (arXiv abstract page,
publisher page, or PDF) and pull the claim from that fetched text. If you
only ever ran WebSearch and never fetched the source itself, the paper is
not yet verified — fetch it or mark it `unverified`.

## Procedure

1. Read `research/papers.md` to see what's already indexed — this run must
   dedupe against it, not re-add existing rows.
2. WebSearch for candidates (arxiv.org, ACM/AAAI/NeurIPS/Science proceedings,
   author pages). Topic argument narrows the search; no argument means a
   general sweep across the CFR family (regret matching, CFR+, MCCFR,
   subgame solving, Deep CFR, Libratus/Pluribus/DeepStack, and adjacent
   citing/cited work).
3. For each candidate not already in `papers.md`:
   - WebFetch the paper's actual page (arXiv/publisher/PDF) to confirm it's
     real and pull one concrete claim from the fetched text.
   - If a PDF is fetchable, download it to `research/papers/` using the
     filename convention `YYYY-firstauthor-short-slug.pdf`.
   - If no PDF is fetchable (paywall, dead link), still add the row, mark it
     `unverified — abstract only`, and record exactly what was confirmed
     (title/venue/year, whatever page was fetchable). Never fabricate a
     local path.
   - Add the row to `papers.md` (title, authors, year, URL, local path or
     blank, status, one-line claim).
4. If WebSearch returns nothing relevant to the topic, do not pad the
   results with weak matches — proceed to step 5 and say so.
5. Before writing the log entry, read the last 3 entries across
   `survey-log.md`, `concepts-log.md`, and `scaffold-log.md`. If the last 3
   are all survey/explain activity with no scaffold-log entry advancing a
   decision, say so explicitly in this entry's next-action line — that's
   the stall this workflow exists to catch.
6. Append one dated entry to `survey-log.md` (append only — never edit a
   past entry):
   - Date, topic (or "general sweep").
   - What was covered this run, and what's new since the last entry.
   - Papers added this run (or "no new results this run").
   - One concrete next action.
   - Stall-check result from step 5.

## Common mistakes

| Mistake | Fix |
|---|---|
| Listing a paper from memory because it's a well-known result | Every row needs a WebFetch this session. If you can't fetch it, mark `unverified` — don't skip the row or silently rely on memory. |
| Treating a WebSearch snippet as verification | Snippets find candidates; only a fetched page/PDF verifies a claim. |
| Re-adding a paper already in `papers.md` | Read `papers.md` first, dedupe before searching. |
| Skipping the log entry when nothing new was found | Still append an entry saying "no new results this run" — silence is the failure mode, not a weak entry. |
| Skipping the stall check because this run found real progress | The check is about the last 3 entries across all logs, not just this one — run it every time. |
