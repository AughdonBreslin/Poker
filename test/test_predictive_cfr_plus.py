import random

import pytest

from solver.cfr.predictive_cfr_plus import train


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
        # Same simultaneous-update, full-traversal structure as cfr_plus.py,
        # so the same fixed 9-node-per-iteration count applies.
        counter = [0]
        train(iterations=37, rng=random.Random(0), node_counter=counter)
        assert counter[0] == 9 * 37

    def test_is_a_no_op_when_not_provided(self):
        avg_value_a, avg_strategy_a = train(iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(iterations=500, rng=random.Random(0), node_counter=[0])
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
            exploitability(train_cfr_plus(iterations, rng=random.Random(seed))[1]) for seed in seeds
        ) / len(seeds)
        avg_predictive_exploitability = sum(
            exploitability(train(iterations, rng=random.Random(seed))[1]) for seed in seeds
        ) / len(seeds)

        assert avg_predictive_exploitability < avg_cfr_plus_exploitability
