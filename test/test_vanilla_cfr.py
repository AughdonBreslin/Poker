import random

import pytest

from solver.cfr.vanilla import cfr, get_strategy, train
from solver.games import kuhn, leduc


class TestGetStrategy:
    def test_normalizes_positive_regrets(self):
        assert get_strategy([3, 1]) == [0.75, 0.25]

    def test_zeroes_out_negative_regrets_before_normalizing(self):
        assert get_strategy([5, -2]) == [1.0, 0.0]

    def test_falls_back_to_uniform_when_no_positive_regret(self):
        assert get_strategy([-1, -5]) == [0.5, 0.5]

    def test_falls_back_to_uniform_when_all_regrets_zero(self):
        assert get_strategy([0, 0]) == [0.5, 0.5]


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
        # Vanilla CFR fully explores both players' actions every iteration
        # for whichever hand chance dealt, so the node count per iteration
        # is fixed, not random: root, "p", "pp", "pb", "pbp", "pbb", "b",
        # "bp", "bb" is exactly the whole Kuhn tree for one deal, 9 nodes.
        counter = [0]
        train(kuhn, iterations=37, rng=random.Random(0), node_counter=counter)
        assert counter[0] == 9 * 37

    def test_is_a_no_op_when_not_provided(self):
        # The counter is opt-in and must not change training behavior.
        avg_value_a, avg_strategy_a = train(kuhn, iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(kuhn, iterations=500, rng=random.Random(0), node_counter=[0])
        assert avg_value_a == avg_value_b
        assert avg_strategy_a == avg_strategy_b


# Captured from this module before it was parameterized over a game, to
# prove the parameterization did not change what CFR computes on Kuhn. The
# refactor changes which module supplies deal/payoff and where the sign of
# the utility is applied, but not how often the rng is drawn from or the
# order the arithmetic happens in, so the output is expected to match
# exactly rather than approximately.
KUHN_REGRESSION_SEED = 12345
KUHN_REGRESSION_ITERATIONS = 2000
KUHN_REGRESSION_VALUE = -0.030432513239773813
KUHN_REGRESSION_STRATEGY = {
    "J": [0.9233081162754265, 0.07669188372457353],
    "Jb": [0.9992784992784993, 0.0007215007215007215],
    "Jp": [0.6351097951798195, 0.36489020482018053],
    "Jpb": [0.9995815061551905, 0.0004184938448095395],
    "K": [0.6189432124124138, 0.3810567875875862],
    "Kb": [0.000778816199376947, 0.9992211838006231],
    "Kp": [0.002336448598130841, 0.9976635514018691],
    "Kpb": [0.0006037582612327829, 0.9993962417387672],
    "Q": [0.9920112781954888, 0.007988721804511273],
    "Qb": [0.6367781432280301, 0.36322185677196983],
    "Qp": [0.9885069817400645, 0.011493018259935553],
    "Qpb": [0.5558741429886143, 0.44412585701138574],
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
    return train(leduc, iterations=20000, rng=random.Random(0))


class TestSignConventionOnLeduc:
    # Leduc breaks the assumption that players strictly alternate: whoever
    # closes round one also acts first in round two. These two nodes are
    # small enough to compute by hand, so they pin down both halves of the
    # convention: cfr() reports utility to player 0 wherever it is called,
    # and each node applies its own sign when turning that into regret.

    def test_player_one_node_reports_utility_to_player_zero(self):
        # cards K/J with a Q on board, history cc/crr: player 1 is at the
        # raise cap and may fold or call. Folding forfeits the 5 they have
        # contributed; calling puts them at 9 and loses at showdown, so the
        # two children are worth +5 and +9 to player 0. Regrets start at
        # zero, so the strategy here is uniform.
        regret_sum, strategy_sum = {}, {}
        util = cfr(leduc, ("K", "J", "Q"), "cc/crr", 1.0, 1.0, regret_sum, strategy_sum)
        assert util == pytest.approx(0.5 * 5 + 0.5 * 9)

    def test_player_one_node_signs_its_own_regret(self):
        regret_sum, strategy_sum = {}, {}
        cfr(leduc, ("K", "J", "Q"), "cc/crr", 1.0, 1.0, regret_sum, strategy_sum)
        # Folding costs player 1 five instead of nine, so it is the better
        # of the two by two, and folding is the action that must show
        # positive regret. Negating on recursion instead would put the
        # positive regret on calling, the action that loses more.
        regrets = regret_sum[leduc.info_set(("K", "J", "Q"), "cc/crr")]
        assert regrets == pytest.approx([2.0, -2.0])

    def test_player_zero_node_signs_its_own_regret(self):
        regret_sum, strategy_sum = {}, {}
        util = cfr(leduc, ("K", "J", "Q"), "cc/cr", 1.0, 1.0, regret_sum, strategy_sum)
        # Player 0 faces a bet holding the winning hand: folding gives -1,
        # calling gives +5, and raising leads to the node above, worth +7.
        assert util == pytest.approx((-1 + 5 + 7) / 3)
        regrets = regret_sum[leduc.info_set(("K", "J", "Q"), "cc/cr")]
        assert regrets == pytest.approx([-1 - 11 / 3, 5 - 11 / 3, 7 - 11 / 3])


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
        # showdown and folding it is strictly dominated. At 20k iterations
        # the worst observed fold probability across the 60 paired
        # information sets that can fold is 0.067, in a rarely reached one.
        _, avg_strategy = trained_leduc
        paired = [info for info in avg_strategy if len(info) > 1 and info[0] == info[1]]
        assert len(paired) == 90
        for info in paired:
            actions = leduc.legal_actions(info[2:])
            if "f" in actions:
                assert avg_strategy[info][actions.index("f")] < 0.10
