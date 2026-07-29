import random

import pytest

from solver.games.kuhn import CARDS, ACTIONS, current_player, is_terminal, legal_actions, payoff, deal


class TestCurrentPlayer:
    def test_player_zero_acts_first(self):
        assert current_player("") == 0

    def test_player_one_acts_after_one_action(self):
        assert current_player("p") == 1

    def test_player_zero_acts_after_two_actions(self):
        assert current_player("pb") == 0


class TestIsTerminal:
    @pytest.mark.parametrize("history", ["", "p", "b", "pb"])
    def test_nonterminal_histories(self, history):
        assert is_terminal(history) is False

    @pytest.mark.parametrize("history", ["pp", "pbp", "pbb", "bp", "bb"])
    def test_terminal_histories(self, history):
        assert is_terminal(history) is True


class TestLegalActions:
    @pytest.mark.parametrize("history", ["", "p", "b", "pb"])
    def test_both_actions_always_legal_before_terminal(self, history):
        assert legal_actions(history) == ACTIONS


class TestPayoff:
    def test_check_check_showdown_higher_card_wins(self):
        assert payoff(("K", "J"), "pp") == 1
        assert payoff(("J", "K"), "pp") == -1

    def test_check_bet_fold_loses_ante_regardless_of_cards(self):
        assert payoff(("K", "J"), "pbp") == -1
        assert payoff(("J", "K"), "pbp") == -1

    def test_check_bet_call_showdown_higher_card_wins_double_pot(self):
        assert payoff(("K", "J"), "pbb") == 2
        assert payoff(("J", "K"), "pbb") == -2

    def test_bet_fold_wins_ante_regardless_of_cards(self):
        assert payoff(("K", "J"), "bp") == 1
        assert payoff(("J", "K"), "bp") == 1

    def test_bet_call_showdown_higher_card_wins_double_pot(self):
        assert payoff(("K", "J"), "bb") == 2
        assert payoff(("J", "K"), "bb") == -2


class TestDeal:
    def test_deals_two_distinct_cards_from_deck(self):
        rng = random.Random(0)
        cards = deal(rng)
        assert len(cards) == 2
        assert cards[0] != cards[1]
        assert set(cards) <= set(CARDS)
