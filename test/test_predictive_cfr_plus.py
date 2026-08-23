import random

import pytest

from solver.games import kuhn, leduc
from solver.cfr.predictive_cfr_plus import predictive_cfr_plus, train


@pytest.fixture(scope="module")
def trained():
    return train(kuhn, iterations=50000, rng=random.Random(0))


class TestTrainOnKuhnPoker:
    def test_converges_to_the_known_game_value(self, trained):
        avg_game_value, _ = trained
        assert avg_game_value == pytest.approx(-1 / 18, abs=0.01)

    def test_worst_card_never_calls_a_bet(self, trained):
        _, avg_strategy = trained
        # Facing a bet with the lowest card always loses at showdown even
        # against a bluff, so calling is strictly dominated by folding.
        assert avg_strategy["Jpb"][1] < 0.02
        assert avg_strategy["Jb"][1] < 0.02

    def test_best_card_always_calls_a_bet(self, trained):
        _, avg_strategy = trained
        # Facing a bet with the highest card always wins at showdown, so
        # calling weakly dominates folding.
        assert avg_strategy["Kpb"][1] > 0.98
        assert avg_strategy["Kb"][1] > 0.98


class TestNodeCounter:
    def test_counts_every_node_of_the_full_kuhn_tree_each_iteration(self):
        # Same simultaneous-update, full-traversal structure as cfr_plus.py,
        # so the same fixed 9-node-per-iteration count applies.
        counter = [0]
        train(kuhn, iterations=37, rng=random.Random(0), node_counter=counter)
        assert counter[0] == 9 * 37

    def test_is_a_no_op_when_not_provided(self):
        avg_value_a, avg_strategy_a = train(kuhn, iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(kuhn, iterations=500, rng=random.Random(0), node_counter=[0])
        assert avg_value_a == avg_value_b
        assert avg_strategy_a == avg_strategy_b


class TestConvergesFasterThanCfrPlus:
    def test_lower_average_exploitability_across_many_seeds(self):
        # research/scaffold-log.md's stated verification plan for this stage:
        # a speed comparison against cfr_plus.py specifically (the stage
        # predictive RM+ actually claims to beat per Farina, Kroer, Sandholm
        # 2020), not a fresh correctness re-check and not a comparison
        # against vanilla again.
        #
        # A single seed is not a reliable comparison here (research/concepts
        # -log.md): chance-sampling means any given information set is only
        # visited on a fraction of iterations, so the prediction ("this will
        # look like last time this info set was visited") is much staler,
        # and therefore noisier, than in the paper's presumably exact-
        # traversal benchmark. Averaged over many seeds, predictive RM+'s
        # edge is real but modest, not the multiple-orders-of-magnitude
        # effect the paper reports for its own (non-chance-sampled) setup.
        from solver.cfr.cfr_plus import train as train_cfr_plus
        from solver.cfr.exploitability import exploitability

        iterations = 1000
        seeds = range(30)

        avg_cfr_plus_exploitability = sum(
            exploitability(kuhn, train_cfr_plus(kuhn, iterations, rng=random.Random(seed))[1]) for seed in seeds
        ) / len(seeds)
        avg_predictive_exploitability = sum(
            exploitability(kuhn, train(kuhn, iterations, rng=random.Random(seed))[1]) for seed in seeds
        ) / len(seeds)

        assert avg_predictive_exploitability < avg_cfr_plus_exploitability


# Captured from predictive_cfr_plus.py before it was parameterized over a game, to prove
# the parameterization did not change what predictive RM+ computes on Kuhn. The
# refactor changes which module supplies deal/payoff and where the sign of
# the utility is applied, but not the order of the arithmetic or how often
# the rng is drawn from, so the output is expected to match exactly rather
# than approximately.
KUHN_REGRESSION_SEED = 12345
KUHN_REGRESSION_ITERATIONS = 2000
KUHN_REGRESSION_VALUE = -0.03135535345587464
KUHN_REGRESSION_STRATEGY = {
    "J": [0.7137212635369953, 0.28627873646300467],
    "Jb": [0.9999992662618389, 7.3373816113477e-07],
    "Jp": [0.6752838981492831, 0.324716101850717],
    "Jpb": [0.9999983455866813, 1.6544133186929081e-06],
    "K": [0.14243571183980136, 0.8575642881601987],
    "Kb": [1.5674570830250668e-06, 0.999998432542917],
    "Kp": [2.3511856245376003e-05, 0.9999764881437546],
    "Kpb": [1.0353809606976048e-05, 0.999989646190393],
    "Q": [0.976204482220447, 0.02379551777955306],
    "Qb": [0.5531444291636839, 0.446855570836316],
    "Qp": [0.999951102121727, 4.889787827299539e-05],
    "Qpb": [0.3641937309623206, 0.6358062690376795],
}


class TestKuhnRegression:
    def test_trained_output_is_bit_identical_to_the_pre_refactor_baseline(self):
        value, strategy = train(
            kuhn,
            iterations=KUHN_REGRESSION_ITERATIONS,
            rng=random.Random(KUHN_REGRESSION_SEED),
        )
        assert value == KUHN_REGRESSION_VALUE
        assert strategy == KUHN_REGRESSION_STRATEGY


@pytest.fixture(scope="module")
def trained_leduc():
    return train(leduc, iterations=5000, rng=random.Random(0))


class TestTrainOnLeducHoldem:
    def test_reaches_every_information_set(self, trained_leduc):
        _, avg_strategy = trained_leduc
        assert len(avg_strategy) == 288

    def test_every_strategy_is_a_distribution_over_the_legal_actions(self, trained_leduc):
        _, avg_strategy = trained_leduc
        for info, strategy in avg_strategy.items():
            history = info[1:] if "/" not in info else info[2:]
            assert len(strategy) == len(leduc.legal_actions(history))
            assert sum(strategy) == pytest.approx(1.0)
            assert all(p >= 0.0 for p in strategy)

    def test_a_pair_with_the_public_card_almost_never_folds(self, trained_leduc):
        # Only one player can pair the board, since each rank appears twice
        # and one of the pair is the public card, so a pair always wins at
        # showdown and folding it is strictly dominated. At 5000
        # iterations the worst fold probability observed across seeds 0-2
        # was 0.0010.
        _, avg_strategy = trained_leduc
        for info, strategy in avg_strategy.items():
            if len(info) > 1 and info[0] == info[1]:
                actions = leduc.legal_actions(info[2:])
                if "f" in actions:
                    assert strategy[actions.index("f")] < 0.01


class TestSignConventionOnLeduc:
    # Leduc breaks the assumption that players strictly alternate: whoever
    # closes round one also acts first in round two. This node is small
    # enough to compute by hand. Cards K/J with a Q on board, history
    # cc/crr: player 1 is at the raise cap and may fold, forfeiting the 5
    # they have contributed, or call, reaching 9 and losing at showdown.
    def test_player_one_node_reports_utility_to_player_zero(self):
        util = predictive_cfr_plus(leduc, ("K", "J", "Q"), "cc/crr", 1.0, 1.0, 1, {}, {}, {})
        assert util == pytest.approx(0.5 * 5 + 0.5 * 9)

    def test_player_one_node_signs_its_own_regret(self):
        regret_sum = {}
        predictive_cfr_plus(leduc, ("K", "J", "Q"), "cc/crr", 1.0, 1.0, 1, regret_sum, {}, {})
        # Folding costs player 1 five instead of nine, so folding is the
        # better action by two and is where positive regret must land.
        # Negating on recursion instead would put it on calling. The second
        # entry is zero rather than -2 because regret-matching+ floors
        # cumulative regret at zero after every update.
        regrets = regret_sum[leduc.info_set(("K", "J", "Q"), "cc/crr")]
        assert regrets == pytest.approx([2.0, 0.0])
