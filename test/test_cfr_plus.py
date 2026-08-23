import random

import pytest

from solver.cfr.cfr_plus import cfr_plus, train
from solver.games import kuhn, leduc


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


def _dominance_strategy_error(avg_strategy):
    # Distance from the two dominance-clear equilibrium anchors (true
    # regardless of the alpha-parametrized equilibrium family): always call
    # facing a bet with the best card, never call facing a bet with the
    # worst card, in either position that decision can arise.
    return sum(
        abs(avg_strategy[info_set][1] - target_call_prob)
        for info_set, target_call_prob in [("Kb", 1.0), ("Kpb", 1.0), ("Jb", 0.0), ("Jpb", 0.0)]
    )


class TestNodeCounter:
    def test_counts_every_node_of_the_full_kuhn_tree_each_iteration(self):
        # Same simultaneous-update, full-traversal structure as vanilla.py,
        # so the same fixed 9-node-per-iteration count applies.
        counter = [0]
        train(kuhn, iterations=37, rng=random.Random(0), node_counter=counter)
        assert counter[0] == 9 * 37

    def test_is_a_no_op_when_not_provided(self):
        avg_value_a, avg_strategy_a = train(kuhn, iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(kuhn, iterations=500, rng=random.Random(0), node_counter=[0])
        assert avg_value_a == avg_value_b
        assert avg_strategy_a == avg_strategy_b


class TestConvergesFasterThanVanillaCfr:
    def test_lower_dominance_strategy_error_at_the_same_iteration_budget(self):
        # research/scaffold-log.md's stated verification plan for this stage:
        # a speed comparison against vanilla.py, not a fresh correctness
        # re-check. The average *game value* is too noisy a metric at low
        # iteration counts to compare reliably (it's a single chance-sampled
        # payoff average, with its own sampling variance independent of
        # strategy quality); distance of the trained strategy from the
        # dominance anchors above is a far more stable signal, and Tammelin
        # 2014's own results (Figure 1) show CFR+'s *average* strategy
        # converging roughly an order of magnitude faster than plain CFR
        # even at the smallest deck sizes tested.
        from solver.cfr.vanilla import train as train_vanilla

        iterations = 500

        _, vanilla_strategy = train_vanilla(kuhn, iterations, rng=random.Random(0))
        _, cfr_plus_strategy = train(kuhn, iterations, rng=random.Random(0))

        assert _dominance_strategy_error(cfr_plus_strategy) < _dominance_strategy_error(vanilla_strategy)


# Captured from cfr_plus.py before it was parameterized over a game, to prove
# the parameterization did not change what CFR+ computes on Kuhn. The
# refactor changes which module supplies deal/payoff and where the sign of
# the utility is applied, but not the order of the arithmetic or how often
# the rng is drawn from, so the output is expected to match exactly rather
# than approximately.
KUHN_REGRESSION_SEED = 12345
KUHN_REGRESSION_ITERATIONS = 2000
KUHN_REGRESSION_VALUE = -0.028518397612074916
KUHN_REGRESSION_STRATEGY = {
    "J": [0.7156341259971046, 0.2843658740028955],
    "Jb": [0.9999992662618389, 7.3373816113477e-07],
    "Jp": [0.6717564500980934, 0.3282435499019067],
    "Jpb": [0.9999983500088644, 1.649991135602599e-06],
    "K": [0.17081825709481155, 0.8291817429051885],
    "Kb": [1.5674570830250668e-06, 0.999998432542917],
    "Kp": [2.3511856245376003e-05, 0.9999764881437546],
    "Kpb": [8.633457961140856e-06, 0.9999913665420389],
    "Q": [0.9746804975151832, 0.02531950248481694],
    "Qb": [0.5490429399073529, 0.45095706009264713],
    "Qp": [0.9999471628938076, 5.283710619238845e-05],
    "Qpb": [0.3708823470928236, 0.6291176529071765],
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
        # was 0.0008.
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
        util = cfr_plus(leduc, ("K", "J", "Q"), "cc/crr", 1.0, 1.0, 1, {}, {})
        assert util == pytest.approx(0.5 * 5 + 0.5 * 9)

    def test_player_one_node_signs_its_own_regret(self):
        regret_sum = {}
        cfr_plus(leduc, ("K", "J", "Q"), "cc/crr", 1.0, 1.0, 1, regret_sum, {})
        # Folding costs player 1 five instead of nine, so folding is the
        # better action by two and is where positive regret must land.
        # Negating on recursion instead would put it on calling. The second
        # entry is zero rather than -2 because regret-matching+ floors
        # cumulative regret at zero after every update.
        regrets = regret_sum[leduc.info_set(("K", "J", "Q"), "cc/crr")]
        assert regrets == pytest.approx([2.0, 0.0])
