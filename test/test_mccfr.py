import random

import pytest

from solver.games import kuhn, leduc
from solver.cfr.mccfr import sample_index, train


@pytest.fixture(scope="module")
def trained():
    return train(kuhn, iterations=200000, rng=random.Random(0))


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
        train(kuhn, iterations=200, rng=random.Random(0), node_counter=counter)
        assert 10 * 200 <= counter[0] <= 14 * 200

    def test_is_a_no_op_when_not_provided(self):
        avg_value_a, avg_strategy_a = train(kuhn, iterations=500, rng=random.Random(0))
        avg_value_b, avg_strategy_b = train(kuhn, iterations=500, rng=random.Random(0), node_counter=[0])
        assert avg_value_a == avg_value_b
        assert avg_strategy_a == avg_strategy_b


# Captured from mccfr.py before it was parameterized over a game, to prove
# the parameterization did not change what MCCFR computes on Kuhn. The
# refactor changes which module supplies deal/payoff and where the sign of
# the utility is applied, but not the order of the arithmetic or how often
# the rng is drawn from, so the output is expected to match exactly rather
# than approximately.
KUHN_REGRESSION_SEED = 12345
KUHN_REGRESSION_ITERATIONS = 2000
KUHN_REGRESSION_VALUE = -0.14093724341148328
KUHN_REGRESSION_STRATEGY = {
    "J": [0.9377397331325337, 0.06226026686746638],
    "Jb": [0.9991830065359477, 0.0008169934640522876],
    "Jp": [0.5862076993546602, 0.41379230064533973],
    "Jpb": [1.0, 0.0],
    "K": [0.6545449601266086, 0.34545503987339143],
    "Kb": [0.0007062146892655367, 0.9992937853107344],
    "Kp": [0.014830508474576272, 0.9851694915254238],
    "Kpb": [0.0, 1.0],
    "Q": [0.9773174239755783, 0.022682576024421752],
    "Qb": [0.6096447537589094, 0.3903552462410906],
    "Qp": [0.9926470588235294, 0.007352941176470588],
    "Qpb": [0.5419744368195912, 0.4580255631804087],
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


class TestSampleIndex:
    class FixedRng:
        def __init__(self, value):
            self.value = value

        def random(self):
            return self.value

    def test_always_picks_a_probability_one_action(self):
        assert sample_index([0.0, 1.0, 0.0], self.FixedRng(0.0)) == 1
        assert sample_index([0.0, 1.0, 0.0], self.FixedRng(0.999)) == 1

    def test_splits_three_actions_at_their_cumulative_boundaries(self):
        strategy = [0.2, 0.3, 0.5]
        assert sample_index(strategy, self.FixedRng(0.0)) == 0
        assert sample_index(strategy, self.FixedRng(0.19)) == 0
        assert sample_index(strategy, self.FixedRng(0.21)) == 1
        assert sample_index(strategy, self.FixedRng(0.49)) == 1
        assert sample_index(strategy, self.FixedRng(0.51)) == 2

    def test_matches_the_two_action_rule_it_replaced(self):
        # Kuhn used `0 if rng.random() < strategy[0] else 1`, and the Kuhn
        # regression test depends on this staying true.
        for threshold in (0.0, 0.3, 0.7, 0.99):
            strategy = [0.5, 0.5]
            expected = 0 if threshold < strategy[0] else 1
            assert sample_index(strategy, self.FixedRng(threshold)) == expected

    def test_consumes_exactly_one_draw(self):
        sampler_rng = random.Random(7)
        sample_index([0.2, 0.3, 0.5], sampler_rng)
        reference = random.Random(7)
        reference.random()
        assert sampler_rng.random() == reference.random()


@pytest.fixture(scope="module")
def trained_leduc():
    return train(leduc, iterations=50000, rng=random.Random(0))


class TestTrainOnLeducHoldem:
    def test_reaches_almost_every_information_set(self, trained_leduc):
        # External sampling follows one sampled opponent action at a time,
        # so an information set sitting behind an action the strategy has
        # learned to avoid may never be visited within a finite budget.
        # This is a property of the algorithm rather than a defect: across
        # seeds 0-2 at 50k iterations it reaches 287 or 288 of the 288, and
        # still 285 to 288 at 100k. The full-traversal algorithms reach all
        # 288 at a tenth of the budget.
        _, avg_strategy = trained_leduc
        assert 285 <= len(avg_strategy) <= 288

    def test_every_strategy_is_a_distribution_over_the_legal_actions(self, trained_leduc):
        _, avg_strategy = trained_leduc
        for info, strategy in avg_strategy.items():
            history = info[1:] if "/" not in info else info[2:]
            assert len(strategy) == len(leduc.legal_actions(history))
            assert sum(strategy) == pytest.approx(1.0)
            assert all(p >= 0.0 for p in strategy)

    def test_a_pair_with_the_public_card_almost_never_folds(self, trained_leduc):
        # Strictly dominated, as in the other stages, but the bound is
        # looser here: each information set is only updated on iterations
        # where sampling reaches it, so per-information-set convergence is
        # slower. Worst observed across seeds 0-2 at 50k was 0.071, against
        # 0.001 for the full-traversal algorithms at a tenth the budget.
        _, avg_strategy = trained_leduc
        for info, strategy in avg_strategy.items():
            if len(info) > 1 and info[0] == info[1]:
                actions = leduc.legal_actions(info[2:])
                if "f" in actions:
                    assert strategy[actions.index("f")] < 0.15
