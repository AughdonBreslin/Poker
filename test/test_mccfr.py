import random

import pytest

from solver.cfr.mccfr import train


@pytest.fixture(scope="module")
def trained():
    return train(iterations=200000, rng=random.Random(0))


class TestTrainOnKuhnPoker:
    def test_converges_to_the_known_game_value(self, trained):
        avg_game_value, _ = trained
        assert avg_game_value == pytest.approx(-1 / 18, abs=0.02)

    def test_worst_card_never_calls_a_bet(self, trained):
        _, avg_strategy = trained
        # Facing a bet with the lowest card always loses at showdown even
        # against a bluff, so calling is strictly dominated by folding.
        assert avg_strategy["Jpb"][1] < 0.05
        assert avg_strategy["Jb"][1] < 0.05

    def test_best_card_always_calls_a_bet(self, trained):
        _, avg_strategy = trained
        # Facing a bet with the highest card always wins at showdown, so
        # calling weakly dominates folding.
        assert avg_strategy["Kpb"][1] > 0.95
        assert avg_strategy["Kb"][1] > 0.95


class TestNodeCounter:
    def test_touches_between_10_and_14_nodes_per_iteration(self):
        # Unlike the full-traversal stages' fixed 9-nodes-per-iteration
        # count, MCCFR's is random (opponent sampling varies which nodes
        # get visited), but bounded: two traversals per iteration (one per
        # player), each visiting the traversing player's root (1) and
        # second decision if reached (0 or 3, since "Xpb" either terminates
        # immediately via the opponent's sampled action or triggers a full
        # 3-node fold/call branch) plus the opponent's two sampled nodes
        # (one per branch) and the resulting terminal (one per branch), so
        # each traversal touches 5 to 7 nodes and each iteration touches 10
        # to 14.
        counter = [0]
        train(iterations=200, rng=random.Random(0), node_counter=counter)
        assert 10 * 200 <= counter[0] <= 14 * 200

    def test_is_a_no_op_when_not_provided(self):
        avg_value_a, avg_strategy_a = train(iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(iterations=500, rng=random.Random(0), node_counter=[0])
        assert avg_value_a == avg_value_b
        assert avg_strategy_a == avg_strategy_b
