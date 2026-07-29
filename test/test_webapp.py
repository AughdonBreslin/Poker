import random

import pytest

from solver.games.kuhn import current_player
from solver.webapp import KuhnSession

UNIFORM_STRATEGY = {}  # empty avg_strategy -> KuhnSession must fall back to uniform bot play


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
