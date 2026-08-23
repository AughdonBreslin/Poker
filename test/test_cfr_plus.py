import random

import pytest

from solver.cfr.cfr_plus import train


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
        train(iterations=37, rng=random.Random(0), node_counter=counter)
        assert counter[0] == 9 * 37

    def test_is_a_no_op_when_not_provided(self):
        avg_value_a, avg_strategy_a = train(iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(iterations=500, rng=random.Random(0), node_counter=[0])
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
        from solver.games import kuhn

        iterations = 500

        _, vanilla_strategy = train_vanilla(kuhn, iterations, rng=random.Random(0))
        _, cfr_plus_strategy = train(iterations, rng=random.Random(0))

        assert _dominance_strategy_error(cfr_plus_strategy) < _dominance_strategy_error(vanilla_strategy)
