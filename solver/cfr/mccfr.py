"""External-sampling MCCFR: Lanctot, Waugh, Zinkevich, Bowling 2009, "Monte
Carlo Sampling for Regret Minimization in Extensive Games" (research/papers.md).

Every prior stage in this project (vanilla, CFR+, predictive RM+) samples
only chance (one dealt hand per iteration) and still walks each player's
entire decision tree in full every iteration. External-sampling MCCFR goes
one step further: for one designated "traversing" player per traversal,
their own decisions are still explored in full, but the *opponent's*
decisions (and chance) are sampled down to a single action each, so only a
fraction of the tree is touched per traversal. Unlike the earlier stages,
this is not an optional simplification layered on top of the same update
rule: which player's actions get sampled versus fully explored is what the
algorithm *is*, so a training iteration here genuinely does two partial
traversals (one per player as the traversing player) rather than one full
one.

The paper's regret update for the traversing player's own information sets
(its Equation 11) has no explicit opponent-reach-probability multiplier,
unlike vanilla.py's/cfr_plus.py's regret update. This is not an
inconsistency: the paper's Lemma 1 shows sampled counterfactual value
equals true counterfactual value on expectation, so the sampling frequency
of the opponent's actions across many iterations statistically substitutes
for the explicit reach-probability weighting that a full traversal needs
within a single iteration.

The paper explicitly defers full implementation detail (including exactly
how the average strategy should be accumulated during external sampling)
to its associated technical report (TR09-15), which is unreachable
(research/papers.md; both the cs.ualberta.ca URL and its ualberta.ca
redirect target return HTTP 403). The strategy-sum accumulation used here,
a plain unweighted increment at each visited opponent information set, is
the standard interpretation that appears throughout the later MCCFR
literature and open implementations, not something stated verbatim in the
NeurIPS paper itself.
"""

import random

from solver.cfr.vanilla import get_strategy


def sample_index(strategy, rng):
    """Draw one action index from a strategy, using a single rng draw.

    Kuhn's two actions allowed a direct comparison against strategy[0];
    Leduc's information sets carry two or three legal actions, so the draw
    walks the cumulative distribution instead. The final clamp only matters
    when floating-point error leaves the cumulative sum a hair under 1.
    """
    threshold = rng.random()
    cumulative = 0.0
    for i, probability in enumerate(strategy):
        cumulative += probability
        if threshold < cumulative:
            return i
    return len(strategy) - 1


def external_sampling_cfr(game, cards, history, traversing_player, rng, regret_sum, strategy_sum, node_counter=None):
    if node_counter is not None:
        node_counter[0] += 1

    if game.is_terminal(history):
        util_to_player0 = game.payoff(cards, history)
        return util_to_player0 if traversing_player == 0 else -util_to_player0

    player = game.current_player(history)
    actions = game.legal_actions(history)
    info_set = game.info_set(cards, history)
    regrets = regret_sum.setdefault(info_set, [0.0] * len(actions))
    strategy = get_strategy(regrets)

    if player == traversing_player:
        # Fully explore the traversing player's own actions (Equation 11):
        # no sampling, and so no importance-weighting correction needed.
        action_values = [0.0] * len(actions)
        for i, action in enumerate(actions):
            action_values[i] = external_sampling_cfr(
                game, cards, history + action, traversing_player, rng, regret_sum, strategy_sum, node_counter
            )
        node_value = sum(strategy[i] * action_values[i] for i in range(len(actions)))
        for i in range(len(actions)):
            regrets[i] += action_values[i] - node_value
        return node_value

    # Opponent's information set: sample a single action from their current
    # regret-matched strategy and follow only that branch.
    strat_sum = strategy_sum.setdefault(info_set, [0.0] * len(actions))
    for i in range(len(actions)):
        strat_sum[i] += strategy[i]

    sampled = sample_index(strategy, rng)
    return external_sampling_cfr(
        game, cards, history + actions[sampled], traversing_player, rng, regret_sum, strategy_sum, node_counter
    )


def train(game, iterations, rng=None, node_counter=None):
    if rng is None:
        rng = random.Random()

    regret_sum = {}
    strategy_sum = {}
    total_util = 0.0

    for _ in range(iterations):
        cards = game.deal(rng)
        total_util += external_sampling_cfr(game, cards, "", 0, rng, regret_sum, strategy_sum, node_counter)
        external_sampling_cfr(game, cards, "", 1, rng, regret_sum, strategy_sum, node_counter)

    avg_game_value = total_util / iterations
    avg_strategy = {info_set: get_strategy(counts) for info_set, counts in strategy_sum.items()}

    return avg_game_value, avg_strategy
