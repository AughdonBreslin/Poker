import random

import pytest

from solver.games.kuhn import current_player
from solver.webapp import KuhnSession

UNIFORM_STRATEGY = {"vanilla": {}, "cfr_plus": {}}  # empty avg_strategy dicts -> uniform bot play


class TestNewHand:
    def test_deals_a_valid_human_card_and_seat(self):
        session = KuhnSession(UNIFORM_STRATEGY, random.Random(0))
        state = session.new_hand()
        assert state["humanCard"] in ("J", "Q", "K")
        assert state["humanSeat"] in (0, 1)

    def test_bot_plays_immediately_if_human_is_not_first_to_act(self):
        rng = random.Random(0)
        # Force human into seat 1 by exhausting rng.choice draws until it lands there.
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        for _ in range(20):
            state = session.new_hand()
            if state["humanSeat"] == 1:
                break
        else:
            pytest.fail("seat 1 never drawn in 20 tries")

        assert len(state["history"]) == 1
        assert current_player(state["history"]) == 1


class TestSeatAlternation:
    def test_first_to_act_seat_switches_every_hand(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        seats = [session.new_hand()["humanSeat"] for _ in range(6)]
        for earlier, later in zip(seats, seats[1:]):
            assert earlier != later


class TestAct:
    def test_advances_history_and_hands_control_back_to_bot(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while state["humanSeat"] != 0:
            state = session.new_hand()

        state = session.act("p")
        assert state["history"][0] == "p"

    def test_rejects_action_once_hand_is_already_terminal(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")

        with pytest.raises(ValueError):
            session.act("p")

    def test_rejects_illegal_action_token(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while state["humanSeat"] != 0:
            state = session.new_hand()

        with pytest.raises(ValueError):
            session.act("x")


class TestTerminalState:
    def test_terminal_state_reveals_bot_card_and_payoff(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")

        assert state["botCard"] in ("J", "Q", "K")
        assert isinstance(state["humanPayoff"], (int, float))
        assert state["legalActions"] == []


class TestAlgorithmSelection:
    def test_defaults_to_the_first_algorithm(self):
        session = KuhnSession(UNIFORM_STRATEGY, random.Random(0))
        state = session.new_hand()
        assert state["algorithm"] == "vanilla"

    def test_set_algorithm_switches_which_strategy_the_bot_uses(self):
        session = KuhnSession(UNIFORM_STRATEGY, random.Random(0))
        session.new_hand()
        session.set_algorithm("cfr_plus")
        assert session.algorithm == "cfr_plus"

    def test_set_algorithm_rejects_an_unknown_name(self):
        session = KuhnSession(UNIFORM_STRATEGY, random.Random(0))
        with pytest.raises(ValueError):
            session.set_algorithm("nonexistent")

    def test_set_algorithm_clears_any_hand_in_progress(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while state["humanSeat"] != 0:
            state = session.new_hand()

        session.set_algorithm("cfr_plus")

        with pytest.raises(ValueError):
            session.act("p")


class TestRunningTotal:
    def test_starts_at_zero(self):
        session = KuhnSession(UNIFORM_STRATEGY, random.Random(0))
        state = session.new_hand()
        assert state["runningTotal"] == 0

    def test_accumulates_the_payoff_of_each_completed_hand(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)

        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")
        first_payoff = state["humanPayoff"]
        assert state["runningTotal"] == first_payoff

        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")
        second_payoff = state["humanPayoff"]
        assert state["runningTotal"] == first_payoff + second_payoff

    def test_new_hand_carries_the_total_forward_without_changing_it(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")
        total_after_first_hand = state["runningTotal"]

        state = session.new_hand()
        assert state["runningTotal"] == total_after_first_hand


class TestRunningTotalIsPerAlgorithm:
    def test_switching_algorithm_starts_that_algorithm_s_total_at_zero(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")

        session.set_algorithm("cfr_plus")

        assert session.running_totals["cfr_plus"] == 0

    def test_switching_back_restores_the_earlier_algorithm_s_own_total(self):
        rng = random.Random(0)
        session = KuhnSession(UNIFORM_STRATEGY, rng)
        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")
        vanilla_total = state["runningTotal"]

        session.set_algorithm("cfr_plus")
        state = session.new_hand()
        while not state["terminal"]:
            state = session.act("p")

        session.set_algorithm("vanilla")

        assert session.running_totals["vanilla"] == vanilla_total
