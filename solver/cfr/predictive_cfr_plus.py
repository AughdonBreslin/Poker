"""Predictive RM+ (PRM+): Farina, Kroer, Sandholm 2020, "Faster Game Solving
via Predictive Blackwell Approachability" (research/papers.md).

Builds on solver/cfr/cfr_plus.py by adding exactly one thing: before
computing this iteration's strategy, cumulative regret is temporarily
biased by a prediction of this iteration's per-action regret, taken to be
the actual per-action regret observed the last time this information set
was visited (the paper's own experiments use this same "predict last
iteration's value" rule, m^t = l^(t-1)). The prediction only affects which
strategy gets played this iteration; the persisted cumulative regret is
still updated afterward using the real observed outcome, exactly as in
plain CFR+, so a wrong prediction cannot corrupt the running total.

Deliberately not implemented: the paper's full benchmark algorithm,
"PCFR+," additionally uses alternating updates and quadratic averaging on
top of predictive RM+. Since cfr_plus.py already deliberately keeps
simultaneous updates and linear averaging instead of replicating CFR+'s
alternating-update structure, this module makes the same choice, changing
only the one variable (the prediction) relative to cfr_plus.py, isolating
it for a clean speed comparison. The paper's own appendix ablation found
linear and quadratic averaging perform similarly and attributed PCFR+'s
speedup mostly to the predictions rather than the averaging scheme, which
is what licenses this simplification. Verification (research/scaffold-log.md)
is a speed comparison against cfr_plus.py on Kuhn poker, not a claim of
fidelity to the paper's full PCFR+ benchmark algorithm.

Measured effect on this chance-sampled implementation, honestly reported
(research/concepts-log.md): the paper's own experiments show predictive
RM+ beating CFR+ on Kuhn poker by orders of magnitude, but that is almost
certainly measured under exact (full-tree) traversal, where every
information set is revisited every iteration, so "last iteration's regret
at this info set" is a fresh, low-lag prediction. Under chance sampling
(a single random deal per iteration, as this whole project's CFR variants
use), any given information set is only reached on a fraction of
iterations, so the stored prediction is often several iterations stale by
the time it is reused. Empirically this dilutes the advantage substantially:
a single training run is not reliably faster than cfr_plus.py (roughly a
coin flip on exploitability at a fixed iteration budget), but averaged over
many seeds there is a real, modest, and consistent edge that grows with
the iteration budget. See test/test_predictive_cfr_plus.py for the
resulting many-seed comparison this motivated.
"""

import random

from solver.cfr.vanilla import get_strategy


def predictive_cfr_plus(game, cards, history, p0, p1, iteration, regret_sum, strategy_sum, predicted_regret, node_counter=None):
    """Return the utility of `history` to player 0. See vanilla.cfr on why
    the sign is applied per node rather than negated on recursion."""
    if node_counter is not None:
        node_counter[0] += 1

    if game.is_terminal(history):
        return game.payoff(cards, history)

    player = game.current_player(history)
    actions = game.legal_actions(history)
    info_set = game.info_set(cards, history)
    regrets = regret_sum.setdefault(info_set, [0.0] * len(actions))
    prediction = predicted_regret.get(info_set, [0.0] * len(actions))
    strategy = get_strategy([regrets[i] + prediction[i] for i in range(len(actions))])
    strat_sum = strategy_sum.setdefault(info_set, [0.0] * len(actions))

    own_reach = p0 if player == 0 else p1
    weight = iteration  # w^T = max(T - d, 0) with d = 0, same as cfr_plus.py
    for i in range(len(actions)):
        strat_sum[i] += own_reach * strategy[i] * weight

    action_utils = [0.0] * len(actions)
    for i, action in enumerate(actions):
        next_history = history + action
        if player == 0:
            action_utils[i] = predictive_cfr_plus(
                game, cards, next_history, p0 * strategy[i], p1, iteration, regret_sum, strategy_sum, predicted_regret, node_counter
            )
        else:
            action_utils[i] = predictive_cfr_plus(
                game, cards, next_history, p0, p1 * strategy[i], iteration, regret_sum, strategy_sum, predicted_regret, node_counter
            )

    node_util = sum(strategy[i] * action_utils[i] for i in range(len(actions)))

    opponent_reach = p1 if player == 0 else p0
    sign = 1 if player == 0 else -1
    this_iteration_regret = [sign * opponent_reach * (action_utils[i] - node_util) for i in range(len(actions))]
    for i in range(len(actions)):
        regrets[i] = max(regrets[i] + this_iteration_regret[i], 0.0)

    predicted_regret[info_set] = this_iteration_regret

    return node_util


def train(game, iterations, rng=None, node_counter=None):
    if rng is None:
        rng = random.Random()

    regret_sum = {}
    strategy_sum = {}
    predicted_regret = {}
    total_util = 0.0

    for t in range(1, iterations + 1):
        cards = game.deal(rng)
        total_util += predictive_cfr_plus(
            game, cards, "", 1.0, 1.0, t, regret_sum, strategy_sum, predicted_regret, node_counter
        )

    avg_game_value = total_util / iterations
    avg_strategy = {info_set: get_strategy(counts) for info_set, counts in strategy_sum.items()}

    return avg_game_value, avg_strategy
