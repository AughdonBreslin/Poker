---
name: research-explain
description: Use when explaining a CFR/poker-solver concept (e.g. "research-explain regret matching", "research-explain CFR+") for the Poker repo's research project, grounded in sources already surveyed rather than free-floating recall.
---

# research-explain

## Overview

Explains a counterfactual regret minimization (CFR) concept on demand,
grounded in sources already in `research/papers.md`. Records the
explanation and its grounding in `research/concepts-log.md`.

Usage: `research-explain <topic>`, e.g. `research-explain regret matching`,
`research-explain CFR+`, `research-explain why Kuhn poker is a reasonable
toy game`.

## Procedure

1. Read `research/papers.md` and check whether the topic is already covered
   by an indexed paper.
2. If covered: write the explanation grounded in that paper's fetched claim.
   Reference the specific row(s) in `papers.md` the explanation draws on —
   don't explain from memory alone even if the topic feels familiar.
3. If not covered: this is a mini `research-survey` for exactly this topic —
   WebSearch for a source, WebFetch it to verify and pull the actual claim
   (same verify-then-save mechanism as `research-survey`, including PDF
   download or `unverified` marking), add the row to `papers.md`, then
   explain from that.
4. Append one dated entry to `concepts-log.md` (append only — never edit a
   past entry): the concept, the explanation, and which paper(s) in
   `papers.md` it's grounded in.

## Common mistakes

| Mistake | Fix |
|---|---|
| Explaining a well-known concept (e.g. "what is regret matching") straight from training knowledge | Ground it in a fetched paper even if the concept is familiar — check `papers.md` first, fetch a new source if it's missing. |
| Citing a paper without opening `papers.md` to check what claim was actually recorded | Read the row; use the claim that's there, not a recalled paraphrase of the paper's abstract. |
| Skipping the concepts-log entry for a "quick" explanation | Every invocation gets a dated entry — that's what lets `research-scaffold` later see what's been explained. |
