"""Cross-algorithm verification on Leduc hold'em.

Kuhn poker has a closed-form equilibrium to check against (test_kuhn.py).
Leduc has no closed form, but it does have a published exact value, solved
by sequence-form linear programming, so there are two independent checks
here rather than one.

The first is agreement: four separately implemented algorithms, two of
which differ in how they traverse the tree, converging on the same game
value and comparable exploitability. Any one of them alone would prove
nothing about the others, and agreement alone could still mean four
implementations sharing one wrong assumption.

The second closes that hole. The published value is external to this
project entirely, so matching it cannot be an artifact of any choice made
here.

Every other number asserted below was read off the runs recorded in
research/scaffold-log.md rather than chosen in advance.
"""

import random

import pytest

from solver.cfr.cfr_plus import train as train_cfr_plus
from solver.cfr.exploitability import exploitability, profile_value
from solver.cfr.mccfr import train as train_mccfr
from solver.cfr.predictive_cfr_plus import train as train_predictive
from solver.cfr.vanilla import train as train_vanilla
from solver.games import leduc

ALGORITHMS = {
    "vanilla": train_vanilla,
    "cfr_plus": train_cfr_plus,
    "predictive": train_predictive,
    "mccfr": train_mccfr,
}

ITERATIONS = 20000
SMALL_ITERATIONS = 2000
SEED = 0


@pytest.fixture(scope="module")
def trained():
    return {name: fn(leduc, iterations=ITERATIONS, rng=random.Random(SEED))[1] for name, fn in ALGORITHMS.items()}


@pytest.fixture(scope="module")
def barely_trained():
    return {name: fn(leduc, iterations=SMALL_ITERATIONS, rng=random.Random(SEED))[1] for name, fn in ALGORITHMS.items()}


class TestEveryAlgorithmApproachesEquilibrium:
    def test_exploitability_is_low_for_each(self, trained):
        # Across all four algorithms and seeds 0-2 at 20k iterations, the
        # observed range was 0.063 to 0.076, against 2.374 for uniform play.
        for name, strategy in trained.items():
            assert exploitability(leduc, strategy) < 0.10, name

    def test_more_iterations_lowers_exploitability_for_each(self, trained, barely_trained):
        for name in ALGORITHMS:
            assert exploitability(leduc, trained[name]) < exploitability(leduc, barely_trained[name]), name


class TestTheAlgorithmsAgree:
    def test_on_the_game_value(self, trained):
        # This is the anchor Leduc does not otherwise have. At 20k
        # iterations the four values spanned 0.009 at this seed, and across
        # seeds 0-2 every one of the twelve runs landed between -0.081 and
        # -0.097.
        values = {name: profile_value(leduc, strategy) for name, strategy in trained.items()}
        assert max(values.values()) - min(values.values()) < 0.03, values
        for name, value in values.items():
            assert -0.13 < value < -0.05, name

    def test_on_which_actions_are_dominated(self, trained):
        # A pair with the public card always wins at showdown, since only
        # one player can pair the board. All four algorithms should have
        # learned not to fold it, whatever else they disagree about.
        for name, strategy in trained.items():
            for info, probabilities in strategy.items():
                if len(info) > 1 and info[0] == info[1]:
                    actions = leduc.legal_actions(info[2:])
                    if "f" in actions:
                        assert probabilities[actions.index("f")] < 0.15, (name, info)

    def test_the_game_value_is_worse_for_the_player_who_acts_first(self, trained):
        for name, strategy in trained.items():
            assert profile_value(leduc, strategy) < 0.0, name


# The expected winnings of the first player under any exact Nash equilibrium
# of two-player Leduc, obtained by sequence-form linear programming and
# quoted in Lanctot et al. 2017 (research/papers.md). External to this
# project, so agreeing with it cannot be an artifact of anything decided
# here.
PUBLISHED_GAME_VALUE = -0.085606424078


class TestAgreementWithThePublishedValue:
    def test_within_the_bound_exploitability_puts_on_the_gap(self, trained):
        # Both the equilibrium value and the value of a strategy pair lie
        # between that pair's two best-response values, and those bracket a
        # range of exactly NashConv, which is twice what exploitability()
        # returns. So the gap cannot exceed that, whatever the training
        # budget, and this assertion needs no tolerance of its own.
        for name, strategy in trained.items():
            gap = abs(profile_value(leduc, strategy) - PUBLISHED_GAME_VALUE)
            assert gap <= 2 * exploitability(leduc, strategy), name

    def test_within_the_observed_gap_at_this_budget(self, trained):
        # Tighter than the bound above, so it catches a regression the bound
        # would sit through. Observed across all four algorithms at 20k
        # iterations: 0.004 to 0.012. At 200k a single run closed to 0.0035.
        for name, strategy in trained.items():
            assert abs(profile_value(leduc, strategy) - PUBLISHED_GAME_VALUE) < 0.03, name
