import random

import pytest

from solver.games.kuhn import CARDS, ACTIONS, current_player, deal, deals, info_set, is_terminal, legal_actions, payoff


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


class TestEquilibriumStrategy:
    def test_is_unexploitable(self):
        from solver.cfr.exploitability import exploitability
        from solver.games import kuhn
        from solver.games.kuhn import EQUILIBRIUM_STRATEGY

        assert exploitability(kuhn, EQUILIBRIUM_STRATEGY) == pytest.approx(0.0, abs=1e-9)

    def test_game_value_to_the_first_to_act_player_is_known_equilibrium_value(self):
        from solver.games.kuhn import EQUILIBRIUM_STRATEGY

        def value(cards, history):
            if is_terminal(history):
                return payoff(cards, history)
            player = current_player(history)
            strategy = EQUILIBRIUM_STRATEGY[cards[player] + history]
            return sum(strategy[i] * value(cards, history + a) for i, a in enumerate(ACTIONS))

        import itertools

        deals = list(itertools.permutations(CARDS, 2))
        avg_value = sum(value(list(cards), "") for cards in deals) / len(deals)
        assert avg_value == pytest.approx(-1 / 18)


class TestInfoSet:
    def test_is_the_acting_player_private_card_and_the_history(self):
        cards = ("J", "K")
        assert info_set(cards, "") == "J"
        assert info_set(cards, "p") == "Kp"
        assert info_set(cards, "pb") == "Jpb"

    def test_hides_the_opponent_card(self):
        assert info_set(("J", "K"), "") == info_set(("J", "Q"), "")


class TestDeals:
    def test_enumerates_every_equally_likely_deal(self):
        all_deals = list(deals())
        assert len(all_deals) == 6
        assert len(set(all_deals)) == 6
        assert all(len(d) == 2 and d[0] != d[1] for d in all_deals)
