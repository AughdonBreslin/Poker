import random
import re

import pytest

from solver.cfr.exploitability import profile_value
from solver.cfr.vanilla import train as train_leduc
from solver.games import leduc
from solver.games.kuhn import current_player
from solver.webapp import (
    LEDUC_ALGORITHMS,
    LEDUC_PUBLISHED_VALUE,
    KuhnSession,
    LeducSession,
    leduc_betting_contexts,
    render_leduc_round_one,
    render_leduc_round_two,
    render_verification_rows,
)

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


class TestLeducBettingContexts:
    def test_six_contexts_in_round_one_and_thirty_in_round_two(self):
        round_one, round_two = leduc_betting_contexts()
        assert len(round_one) == 6
        assert len(round_two) == 30

    def test_round_two_contexts_are_five_continuations_by_six_decisions(self):
        _, round_two = leduc_betting_contexts()
        assert sorted({c for c, _, _ in round_two}) == ["cc", "crc", "crrc", "rc", "rrc"]
        assert sorted({d for _, d, _ in round_two}) == ["", "c", "cr", "crr", "r", "rr"]

    def test_contexts_are_listed_in_tree_order(self):
        # Reading left to right across the page should follow the betting
        # down the tree. Ordering by length instead puts "r" before "cr",
        # which reads as a jump back up it.
        round_one, _ = leduc_betting_contexts()
        assert [decision for decision, _ in round_one] == ["", "c", "cr", "crr", "r", "rr"]


@pytest.fixture(scope="module")
def leduc_strategy():
    _, strategy = train_leduc(leduc, iterations=2000, rng=random.Random(0))
    return strategy


def rendered_cells(html):
    """(information set, readout) for every cell in a rendered plate."""
    return re.findall(r'title="([^"]+?) &mdash; ([^"]+)"', html)


class TestLeducPlates:
    def test_round_one_plate_shows_its_eighteen_information_sets(self, leduc_strategy):
        cells = rendered_cells(render_leduc_round_one(leduc_strategy))
        info_sets = [info for info, _ in cells]
        assert len(info_sets) == 18
        assert len(set(info_sets)) == 18
        assert not any("/" in info for info in info_sets)

    def test_round_two_plate_shows_its_270_information_sets(self, leduc_strategy):
        cells = rendered_cells(render_leduc_round_two(leduc_strategy))
        info_sets = [info for info, _ in cells]
        assert len(info_sets) == 270
        assert len(set(info_sets)) == 270
        assert all("/" in info for info in info_sets)

    def test_together_they_show_the_whole_strategy_and_nothing_else(self, leduc_strategy):
        # The point of the page: every information set, once each. An earlier
        # version derived the column groups per row group and drew each cell
        # five times over.
        html = render_leduc_round_one(leduc_strategy) + render_leduc_round_two(leduc_strategy)
        assert {info for info, _ in rendered_cells(html)} == set(leduc_strategy)

    def test_every_bar_has_one_segment_per_legal_action(self, leduc_strategy):
        html = render_leduc_round_one(leduc_strategy) + render_leduc_round_two(leduc_strategy)
        for bar in re.findall(r'<div class="bar[^"]*"[^>]*>(.*?)</div>', html):
            info = re.findall(r'class="a-([fcr])"', bar)
            assert 2 <= len(info) <= 3

    def test_paired_holdings_are_the_ones_ringed(self, leduc_strategy):
        html = render_leduc_round_two(leduc_strategy)
        ringed = re.findall(r'<div class="bar is-pair"[^>]*? title="([^"]+?) &mdash;', html)
        # A private card matching the public card, which only one player can
        # hold, so it always wins at showdown.
        assert len(ringed) == 90
        assert all(info[0] == info[1] for info in ringed)


class TestLeducVerificationTable:
    def test_reports_each_algorithm_against_the_published_value(self, leduc_strategy):
        trained = {
            algo: {"strategy": leduc_strategy, "nodes_per_iteration": 85.0}
            for algo in LEDUC_ALGORITHMS
        }
        rows = render_verification_rows(trained)
        assert rows.count("<tr>") == len(LEDUC_ALGORITHMS)
        gap = abs(profile_value(leduc, leduc_strategy) - LEDUC_PUBLISHED_VALUE)
        assert f"{gap:.4f}" in rows


def leduc_session(seed=0):
    strategies = {name: {} for name in ("vanilla", "cfr_plus")}
    return LeducSession(strategies, random.Random(seed))


def play_out(session, choose=lambda state: state["legalActions"][-1]):
    state = session.new_hand()
    while not state["terminal"]:
        state = session.act(choose(state))
    return state


class TestLeducSession:
    def test_deals_a_private_card_and_hides_the_board_until_round_two(self):
        state = leduc_session().new_hand()
        assert state["humanCard"] in leduc.RANKS
        assert state["boardCard"] is None
        # Both antes are in before anyone acts, and the bot may already have
        # acted when the human has the second seat.
        assert state["pot"] >= 2
        assert state["youPutIn"] >= 1

    def test_shows_the_board_card_once_round_one_closes(self):
        session = leduc_session()
        state = session.new_hand()
        while not state["terminal"] and state["boardCard"] is None:
            state = session.act("c")
        assert state["boardCard"] in leduc.RANKS

    def test_only_offers_actions_the_rules_allow(self):
        session = leduc_session()
        state = session.new_hand()
        assert set(state["legalActions"]) <= set("fcr")
        assert "f" not in state["legalActions"] or state["toCall"] > 0

    def test_rejects_an_action_that_is_not_legal_here(self):
        # Folding with nothing to call is the rule the session has to refuse.
        session = leduc_session()
        state = session.new_hand()
        while state["terminal"] or state["toCall"]:
            state = session.new_hand()
        assert "f" not in state["legalActions"]
        with pytest.raises(ValueError):
            session.act("f")

    def test_rejects_acting_before_a_hand_is_dealt(self):
        with pytest.raises(ValueError):
            leduc_session().act("c")

    def test_reports_what_calling_costs_and_what_raising_makes_it(self):
        session = leduc_session()
        state = session.new_hand()
        while not state["terminal"] and not state["toCall"]:
            if "r" not in state["legalActions"]:
                break
            state = session.act("r")
        if not state["terminal"] and state["toCall"]:
            assert state["raiseTo"] > state["youPutIn"] + state["toCall"]

    def test_a_finished_hand_shows_both_cards_and_scores_it(self):
        state = play_out(leduc_session())
        assert state["botCard"] in leduc.RANKS
        assert state["humanPayoff"] == state["runningTotal"]

    def test_the_running_total_accumulates_per_algorithm(self):
        session = leduc_session()
        first = play_out(session)["humanPayoff"]
        second = play_out(session)["humanPayoff"]
        assert session.running_totals["vanilla"] == first + second
        assert session.running_totals["cfr_plus"] == 0

    def test_seats_alternate_between_hands(self):
        session = leduc_session()
        seats = [play_out(session)["humanSeat"] for _ in range(4)]
        assert seats[0] != seats[1] and seats[1] != seats[2] and seats[2] != seats[3]

    def test_the_log_names_the_board_card_at_the_round_boundary(self):
        session = leduc_session()
        state = session.new_hand()
        while not state["terminal"] and state["boardCard"] is None:
            state = session.act("c")
        assert any(line.startswith("Board card:") for line in state["log"])

    def test_the_log_calls_a_matched_bet_a_call_and_an_unmatched_one_a_bet(self):
        session = leduc_session()
        state = session.new_hand()
        while not state["terminal"] and "r" in state["legalActions"]:
            was_facing = state["toCall"] > 0
            state = session.act("r")
            assert any(("raised" if was_facing else "bet") in line for line in state["log"])
            break

    def test_every_hand_ends(self):
        # Folding, calling and raising all terminate: no line of play loops.
        session = leduc_session()
        for choice in ("f", "c", "r"):
            for _ in range(20):
                state = play_out(session, lambda s, c=choice: c if c in s["legalActions"] else s["legalActions"][0])
                assert state["terminal"]
