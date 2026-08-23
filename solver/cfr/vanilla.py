"""Vanilla (chance-sampled) CFR: Algorithm 1 of Neller & Lanctot 2013,
"An Introduction to Counterfactual Regret Minimization" (research/papers.md).

Each iteration deals a fresh random hand, then recurses the full game tree
for both players' actions, accumulating counterfactual regret per
information set via regret matching.

The game is a parameter rather than an import: any module exposing deal,
current_player, is_terminal, legal_actions, payoff and info_set can be
trained, so one implementation serves both Kuhn and Leduc.
"""

import random


def get_strategy(regret_sum):
    positive_regrets = [max(r, 0.0) for r in regret_sum]
    total = sum(positive_regrets)

    if total <= 0:
        return [1.0 / len(regret_sum)] * len(regret_sum)

    return [r / total for r in positive_regrets]


def cfr(game, cards, history, p0, p1, regret_sum, strategy_sum, node_counter=None):
    """Return the utility of `history` to player 0.

    Utility is always reported from player 0's point of view, and each
    decision node applies its own sign when turning it into regret. The
    alternative, negating on every recursion, assumes the players strictly
    alternate; Leduc's round boundary breaks that, since the player who
    closes round one also acts first in round two.
    """
    if node_counter is not None:
        node_counter[0] += 1

    if game.is_terminal(history):
        return game.payoff(cards, history)

    player = game.current_player(history)
    actions = game.legal_actions(history)
    info_set = game.info_set(cards, history)

    # Sized to the actions legal here rather than to a global action count.
    # The betting history is part of the information set, so the legal
    # actions are the same on every visit to it.
    regrets = regret_sum.setdefault(info_set, [0.0] * len(actions))
    strategy = get_strategy(regrets)
    strat_sum = strategy_sum.setdefault(info_set, [0.0] * len(actions))

    own_reach = p0 if player == 0 else p1
    for i in range(len(actions)):
        strat_sum[i] += own_reach * strategy[i]

    action_utils = [0.0] * len(actions)
    for i, action in enumerate(actions):
        next_history = history + action
        if player == 0:
            action_utils[i] = cfr(game, cards, next_history, p0 * strategy[i], p1, regret_sum, strategy_sum, node_counter)
        else:
            action_utils[i] = cfr(game, cards, next_history, p0, p1 * strategy[i], regret_sum, strategy_sum, node_counter)

    node_util = sum(strategy[i] * action_utils[i] for i in range(len(actions)))

    opponent_reach = p1 if player == 0 else p0
    sign = 1 if player == 0 else -1
    for i in range(len(actions)):
        regrets[i] += sign * opponent_reach * (action_utils[i] - node_util)

    return node_util


def train(game, iterations, rng=None, node_counter=None):
    if rng is None:
        rng = random.Random()

    regret_sum = {}
    strategy_sum = {}
    total_util = 0.0

    for _ in range(iterations):
        cards = game.deal(rng)
        total_util += cfr(game, cards, "", 1.0, 1.0, regret_sum, strategy_sum, node_counter)

    avg_game_value = total_util / iterations
    avg_strategy = {info_set: get_strategy(counts) for info_set, counts in strategy_sum.items()}

    return avg_game_value, avg_strategy
