import itertools
import random

import pytest

from solver.games.leduc import (
    ACTIONS,
    ANTE,
    BET_SIZES,
    DECK,
    RANKS,
    current_player,
    deal,
    deals,
    bet_size,
    contributions,
    is_terminal,
    legal_actions,
    info_set,
    payoff,
)


class TestDeck:
    def test_six_cards_two_of_each_rank(self):
        assert len(DECK) == 6
        assert set(DECK) == set(RANKS)
        for rank in RANKS:
            assert DECK.count(rank) == 2


class TestDeal:
    def test_deals_three_cards_from_the_deck(self):
        rng = random.Random(0)
        cards = deal(rng)
        assert len(cards) == 3
        assert set(cards) <= set(RANKS)

    def test_never_deals_a_rank_more_than_twice(self):
        rng = random.Random(0)
        for _ in range(200):
            cards = deal(rng)
            for rank in RANKS:
                assert cards.count(rank) <= 2


class TestCurrentPlayer:
    @pytest.mark.parametrize(
        "history,player",
        [
            ("", 0),
            ("c", 1),
            ("cr", 0),
            ("crr", 1),
            ("r", 1),
            ("rr", 0),
        ],
    )
    def test_alternates_within_round_one(self, history, player):
        assert current_player(history) == player

    @pytest.mark.parametrize(
        "history,player",
        [
            ("cc/", 0),
            ("cc/c", 1),
            ("cc/cr", 0),
            ("rc/", 0),
            ("crrc/r", 1),
        ],
    )
    def test_restarts_at_player_zero_in_round_two(self, history, player):
        assert current_player(history) == player

    def test_same_player_can_act_twice_across_the_round_boundary(self):
        # Player 0 calls to close round one, then acts first again in round two.
        assert current_player("cr") == 0
        assert current_player("crc/") == 0


class TestIsTerminal:
    @pytest.mark.parametrize("history", ["", "c", "cr", "crr", "r", "rr"])
    def test_round_one_decision_histories_are_not_terminal(self, history):
        assert is_terminal(history) is False

    @pytest.mark.parametrize("history", ["cc/", "crc/", "crrc/", "rc/", "rrc/"])
    def test_closing_round_one_is_not_terminal(self, history):
        assert is_terminal(history) is False

    @pytest.mark.parametrize("history", ["cc/c", "cc/cr", "cc/crr", "cc/r", "cc/rr"])
    def test_round_two_decision_histories_are_not_terminal(self, history):
        assert is_terminal(history) is False

    @pytest.mark.parametrize("history", ["rf", "rrf", "crf", "crrf"])
    def test_a_fold_in_round_one_is_terminal(self, history):
        assert is_terminal(history) is True

    @pytest.mark.parametrize("history", ["cc/rf", "cc/rrf", "cc/crf", "cc/crrf"])
    def test_a_fold_in_round_two_is_terminal(self, history):
        assert is_terminal(history) is True

    @pytest.mark.parametrize("history", ["cc/cc", "cc/crc", "cc/crrc", "cc/rc", "cc/rrc"])
    def test_closing_round_two_is_terminal(self, history):
        assert is_terminal(history) is True

    def test_a_history_without_the_round_separator_parses_the_same(self):
        # The tree walk builds histories by appending one action character, so
        # the separator is a display convention, not part of what CFR produces.
        assert is_terminal("cccc") is True
        assert is_terminal("ccc") is False


class TestLegalActions:
    @pytest.mark.parametrize("history", ["", "c", "cc/", "cc/c"])
    def test_folding_is_illegal_with_no_bet_outstanding(self, history):
        assert legal_actions(history) == ("c", "r")

    @pytest.mark.parametrize("history", ["r", "cr", "cc/r", "cc/cr"])
    def test_facing_a_bet_all_three_actions_are_legal(self, history):
        assert legal_actions(history) == ACTIONS

    @pytest.mark.parametrize("history", ["rr", "crr", "cc/rr", "cc/crr"])
    def test_raising_is_illegal_at_the_cap_of_two_raises_per_round(self, history):
        assert legal_actions(history) == ("f", "c")

    def test_the_raise_cap_resets_in_round_two(self):
        assert legal_actions("crrc/") == ("c", "r")

    def test_rejects_a_terminal_history(self):
        with pytest.raises(ValueError):
            legal_actions("rf")


class TestBettingStructure:
    def test_ante_and_bet_sizes_match_the_standard_variant(self):
        assert ANTE == 1
        assert BET_SIZES == (2, 4)


class TestIllegalHistories:
    def test_rejects_a_fold_with_no_bet_outstanding(self):
        with pytest.raises(ValueError):
            is_terminal("f")

    def test_rejects_a_third_raise_in_a_round(self):
        with pytest.raises(ValueError):
            is_terminal("rrr")

    def test_rejects_an_action_after_the_hand_is_over(self):
        with pytest.raises(ValueError):
            is_terminal("rfc")


class TestPayoffOnAFold:
    def test_folder_loses_only_what_they_contributed(self):
        # Player 0 bets, player 1 folds having posted only the ante.
        assert payoff(("K", "J", "Q"), "rf") == 1
        assert payoff(("J", "K", "Q"), "rf") == 1

    def test_fold_payoff_ignores_the_cards(self):
        assert payoff(("K", "J", "Q"), "crf") == -1
        assert payoff(("J", "K", "Q"), "crf") == -1

    def test_folding_to_a_raise_forfeits_the_bet_already_made(self):
        # Player 0 bets to 3, player 1 raises to 5, player 0 folds.
        assert payoff(("K", "J", "Q"), "rrf") == -3
        # Player 1 bets to 3, player 0 raises to 5, player 1 folds.
        assert payoff(("K", "J", "Q"), "crrf") == 3

    def test_round_two_fold_uses_round_two_bet_size(self):
        assert payoff(("K", "J", "Q"), "cc/rf") == 1
        # Both call to 3 in round one; player 0 bets to 7 and folds to a raise.
        assert payoff(("K", "J", "Q"), "rc/rrf") == -7


class TestPayoffAtShowdown:
    def test_higher_private_rank_wins_the_opponent_contribution(self):
        assert payoff(("K", "Q", "J"), "cc/cc") == 1
        assert payoff(("J", "Q", "K"), "cc/cc") == -1

    def test_a_pair_with_the_public_card_beats_a_higher_unpaired_card(self):
        assert payoff(("J", "K", "J"), "cc/cc") == 1
        assert payoff(("K", "J", "J"), "cc/cc") == -1

    def test_equal_private_ranks_split(self):
        assert payoff(("Q", "Q", "J"), "cc/cc") == 0
        assert payoff(("Q", "Q", "J"), "rrc/rrc") == 0

    def test_showdown_pays_the_matched_contribution(self):
        assert payoff(("K", "J", "Q"), "rc/cc") == 3
        assert payoff(("K", "J", "Q"), "rrc/cc") == 5
        assert payoff(("K", "J", "Q"), "cc/rrc") == 9
        assert payoff(("K", "J", "Q"), "rrc/rrc") == 13

    def test_the_largest_pot_is_twenty_six(self):
        assert 2 * payoff(("K", "J", "Q"), "rrc/rrc") == 26


class TestPayoffIsZeroSumOverTheDeal:
    @pytest.mark.parametrize(
        "history", ["cc/cc", "rc/cc", "rrc/rrc", "crc/rc", "cc/crrc"]
    )
    def test_showdown_payoffs_sum_to_zero_across_all_deals(self, history):
        deals = list(itertools.permutations(DECK, 3))
        assert len(deals) == 120
        assert sum(payoff(cards, history) for cards in deals) == 0


class TestPayoffRejectsNonTerminalHistories:
    @pytest.mark.parametrize("history", ["", "cr", "cc/", "cc/rr"])
    def test_raises_on_a_history_where_the_hand_is_still_live(self, history):
        with pytest.raises(ValueError):
            payoff(("K", "J", "Q"), history)


def walk_tree(cards):
    """Yield (info_set, history) for every decision node reachable on a deal."""
    stack = [""]
    while stack:
        history = stack.pop()
        if is_terminal(history):
            continue
        yield info_set(cards, history), history
        for action in legal_actions(history):
            stack.append(history + action)


ALL_DEALS = list(itertools.permutations(DECK, 3))


class TestInfoSet:
    def test_round_one_is_the_private_rank_and_the_history(self):
        cards = ("J", "Q", "K")
        assert info_set(cards, "") == "J"
        assert info_set(cards, "c") == "Qc"
        assert info_set(cards, "cr") == "Jcr"

    def test_round_two_adds_the_public_rank_and_marks_the_reveal(self):
        cards = ("J", "Q", "K")
        assert info_set(cards, "cc/") == "JKcc/"
        assert info_set(cards, "cc/r") == "QKcc/r"
        assert info_set(cards, "crc/rr") == "JKcrc/rr"

    def test_the_separator_is_reconstructed_from_the_action_sequence(self):
        cards = ("J", "Q", "K")
        assert info_set(cards, "ccr") == info_set(cards, "cc/r")

    def test_hides_the_opponent_private_card(self):
        assert info_set(("J", "Q", "K"), "") == info_set(("J", "K", "K"), "")
        assert info_set(("Q", "J", "K"), "c") == info_set(("K", "J", "K"), "c")

    def test_rejects_a_terminal_history(self):
        with pytest.raises(ValueError):
            info_set(("J", "Q", "K"), "rf")


class TestInformationSetCount:
    def test_the_game_has_288_information_sets(self):
        # Round one: 6 decision histories times 3 private ranks = 18.
        # Round two: 5 round-one histories that reach it, times 6 decision
        # histories, times 9 private/public rank pairs = 270.
        found = {info for cards in ALL_DEALS for info, _ in walk_tree(cards)}
        assert len(found) == 288

    def test_eighteen_of_them_are_in_round_one(self):
        found = {info for cards in ALL_DEALS for info, _ in walk_tree(cards)}
        assert len([info for info in found if "/" not in info]) == 18

    def test_the_legal_action_set_is_constant_within_an_information_set(self):
        # Per-information-set regret arrays are sized once, at the node where
        # they are created, so the legal actions must not vary by visit.
        actions_by_info = {}
        for cards in ALL_DEALS:
            for info, history in walk_tree(cards):
                actions = legal_actions(history)
                assert actions_by_info.setdefault(info, actions) == actions


class TestDeals:
    def test_enumerates_every_equally_likely_deal(self):
        all_deals = list(deals())
        assert len(all_deals) == 120
        assert all(len(d) == 3 for d in all_deals)

    def test_never_uses_a_rank_more_than_twice(self):
        for d in deals():
            for rank in RANKS:
                assert d.count(rank) <= 2

    def test_matches_the_deals_the_other_tests_enumerate_by_hand(self):
        assert sorted(deals()) == sorted(ALL_DEALS)



class TestContributions:
    def test_both_players_start_on_the_ante(self):
        assert contributions("") == (1, 1)
        assert contributions("c") == (1, 1)

    def test_a_bet_and_a_raise_use_the_round_one_size(self):
        assert contributions("r") == (3, 1)
        assert contributions("rr") == (3, 5)
        assert contributions("rrc") == (5, 5)

    def test_round_two_uses_the_larger_size(self):
        assert contributions("cc/r") == (5, 1)
        assert contributions("rc/rr") == (7, 11)
        assert contributions("rrc/rrc") == (13, 13)

    def test_a_fold_leaves_the_pot_where_it_stood(self):
        assert contributions("rf") == (3, 1)
        assert contributions("crrf") == (5, 3)


class TestBetSize:
    def test_is_two_in_round_one_and_four_in_round_two(self):
        assert bet_size("") == 2
        assert bet_size("cr") == 2
        assert bet_size("cc/") == 4
        assert bet_size("crrc/cr") == 4

    def test_rejects_a_terminal_history(self):
        with pytest.raises(ValueError):
            bet_size("rf")
