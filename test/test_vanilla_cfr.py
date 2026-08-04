import random

import pytest

from solver.cfr.vanilla import get_strategy, train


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
    return train(iterations=50000, rng=random.Random(0))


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
        train(iterations=37, rng=random.Random(0), node_counter=counter)
        assert counter[0] == 9 * 37

    def test_is_a_no_op_when_not_provided(self):
        # The counter is opt-in and must not change training behavior.
        avg_value_a, avg_strategy_a = train(iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(iterations=500, rng=random.Random(0), node_counter=[0])
        assert avg_value_a == avg_value_b
        assert avg_strategy_a == avg_strategy_b
