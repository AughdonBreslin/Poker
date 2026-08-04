"""Vanilla (chance-sampled) CFR: Algorithm 1 of Neller & Lanctot 2013,
"An Introduction to Counterfactual Regret Minimization" (research/papers.md).

Each iteration deals a fresh random hand, then recurses the full game tree
for both players' actions, accumulating counterfactual regret per
information set via regret matching.
"""

import random

from solver.games.kuhn import ACTIONS, current_player, deal, is_terminal, payoff


def get_strategy(regret_sum):
    positive_regrets = [max(r, 0.0) for r in regret_sum]
    total = sum(positive_regrets)

    if total <= 0:
        return [1.0 / len(regret_sum)] * len(regret_sum)

    return [r / total for r in positive_regrets]


def cfr(cards, history, p0, p1, regret_sum, strategy_sum, node_counter=None):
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
    for i in range(len(ACTIONS)):
        strat_sum[i] += own_reach * strategy[i]

    action_utils = [0.0] * len(ACTIONS)
    for i, action in enumerate(ACTIONS):
        next_history = history + action
        if player == 0:
            action_utils[i] = -cfr(cards, next_history, p0 * strategy[i], p1, regret_sum, strategy_sum, node_counter)
        else:
            action_utils[i] = -cfr(cards, next_history, p0, p1 * strategy[i], regret_sum, strategy_sum, node_counter)

    node_util = sum(strategy[i] * action_utils[i] for i in range(len(ACTIONS)))

    opponent_reach = p1 if player == 0 else p0
    for i in range(len(ACTIONS)):
        regrets[i] += opponent_reach * (action_utils[i] - node_util)

    return node_util


def train(iterations, rng=None, node_counter=None):
    if rng is None:
        rng = random.Random()

    regret_sum = {}
    strategy_sum = {}
    total_util = 0.0

    for _ in range(iterations):
        cards = deal(rng)
        total_util += cfr(cards, "", 1.0, 1.0, regret_sum, strategy_sum, node_counter)

    avg_game_value = total_util / iterations
    avg_strategy = {info_set: get_strategy(counts) for info_set, counts in strategy_sum.items()}

    return avg_game_value, avg_strategy
