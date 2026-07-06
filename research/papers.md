# Papers

Annotated bibliography index for the CFR poker solver research workflow.
Updated in place (unlike the logs, which are append-only): a row can gain a
local PDF path or have its `unverified` flag cleared on a later run.

Every row must be backed by something actually fetched (WebFetch or a
downloaded PDF) in the session that added it — never a citation recalled
from training data alone. Paywalled or otherwise unfetchable papers are
still listed, marked `unverified — abstract only`, with a note on what was
actually confirmed.

| Title | Authors | Year | URL | Local path | Status | Claim |
|---|---|---|---|---|---|---|
| Regret Minimization in Games with Incomplete Information | Zinkevich, Johanson, Bowling, Piccione | 2007 | https://proceedings.neurips.cc/paper/2007/file/08d98638c6fcd194a4b1e6992063e944-Paper.pdf | papers/2007-zinkevich-regret-minimization-in-games.pdf | verified | Introduces counterfactual regret (CFR); minimizing per-information-set counterfactual regret bounds overall regret and lets the authors solve poker variants far larger than prior methods handled. |
| Solving Large Imperfect Information Games Using CFR+ | Tammelin | 2014 | https://arxiv.org/abs/1407.5042 | papers/2014-tammelin-solving-large-games-cfr-plus.pdf | verified | CFR+ typically outperforms prior CFR algorithms by an order of magnitude or more in computation time, while potentially requiring less memory. |
| Heads-up Limit Hold'em Poker is Solved | Bowling, Burch, Johanson, Tammelin | 2015 | https://www.science.org/doi/10.1126/science.1259433 | papers/2015-bowling-heads-up-limit-holdem-solved.pdf | verified | Using CFR+, heads-up limit Texas hold'em is essentially weakly solved — the first imperfect-information game played competitively by humans to be solved — and the dealer's advantage is formally confirmed. |
| Superhuman AI for Multiplayer Poker | Brown, Sandholm | 2019 | https://www.science.org/doi/10.1126/science.aay2400 | papers/2019-brown-superhuman-ai-multiplayer-poker.pdf | verified | Pluribus, built on a CFR-derived blueprint plus real-time search adapted for the n-player non-zero-sum setting, beat elite professionals in six-player no-limit hold'em over 10,000 hands. |
