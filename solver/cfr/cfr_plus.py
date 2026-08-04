"""CFR+: Tammelin 2014, "Solving Large Imperfect Information Games Using
CFR+" (research/papers.md).

Builds on solver/cfr/vanilla.py's chance-sampled, simultaneous-update
traversal, adding CFR+'s two named contributions from the paper:

- Regret-matching+ (Section 2): cumulative regret is floored at zero after
  every update, R+,T = max(R+,T-1 + regret, 0), not only when computing a
  strategy from it. Negative regret is discarded immediately rather than
  left to accumulate and drag on recovery.
- Weighted averaging (Section 2): later iterations count more toward the
  average strategy, weight w^T = max(T - d, 0). This implementation uses
  d = 0 (linear weighting from the first iteration); the paper's "averaging
  delay" d is not exposed as a parameter here.

Deliberately not implemented: Tammelin's Algorithm 1 is specifically the
vector-form, alternating-update variant (one player's regrets updated per
traversal pass, alternating which player each pass). This implementation
keeps vanilla.py's simultaneous-update traversal (both players updated in
one recursive pass) instead, matching this project's existing chance-sampled
CFR structure rather than Algorithm 1's exact traversal shape. Verification
(research/scaffold-log.md) is a speed comparison against vanilla.py on Kuhn
poker, not a claim of fidelity to Algorithm 1's traversal structure.
"""

import random

from solver.cfr.vanilla import get_strategy
from solver.games.kuhn import ACTIONS, current_player, deal, is_terminal, payoff


def cfr_plus(cards, history, p0, p1, iteration, regret_sum, strategy_sum, node_counter=None):
    if node_counter is not None:
        node_counter[0] += 1

    player = current_player(history)

    if is_terminal(history):
        util_to_player0 = payoff(cards, history)
        return util_to_player0 if player == 0 else -util_to_player0

    info_set = cards[player] + history
    regrets = regret_sum.setdefault(info_set, [0.0] * len(ACTIONS))
    strategy = get_strategy(regrets)
    strat_sum = strategy_sum.setdefault(info_set, [0.0] * len(ACTIONS))

    own_reach = p0 if player == 0 else p1
    weight = iteration  # w^T = max(T - d, 0) with d = 0
    for i in range(len(ACTIONS)):
        strat_sum[i] += own_reach * strategy[i] * weight

    action_utils = [0.0] * len(ACTIONS)
    for i, action in enumerate(ACTIONS):
        next_history = history + action
        if player == 0:
            action_utils[i] = -cfr_plus(
                cards, next_history, p0 * strategy[i], p1, iteration, regret_sum, strategy_sum, node_counter
            )
        else:
            action_utils[i] = -cfr_plus(
                cards, next_history, p0, p1 * strategy[i], iteration, regret_sum, strategy_sum, node_counter
            )

    node_util = sum(strategy[i] * action_utils[i] for i in range(len(ACTIONS)))

    opponent_reach = p1 if player == 0 else p0
    for i in range(len(ACTIONS)):
        regrets[i] = max(regrets[i] + opponent_reach * (action_utils[i] - node_util), 0.0)

    return node_util


def train(iterations, rng=None, node_counter=None):
    if rng is None:
        rng = random.Random()

    regret_sum = {}
    strategy_sum = {}
    total_util = 0.0

    for t in range(1, iterations + 1):
        cards = deal(rng)
        total_util += cfr_plus(cards, "", 1.0, 1.0, t, regret_sum, strategy_sum, node_counter)

    avg_game_value = total_util / iterations
    avg_strategy = {info_set: get_strategy(counts) for info_set, counts in strategy_sum.items()}

    return avg_game_value, avg_strategy
