from card import Card, ACE, KING, SPADE, HEART
from hand import Hand
from player import Player


class TestPlayer:
    def test_player_creation_defaults(self):
        player = Player(0, 1000)
        assert player.number == 0
        assert player.stackSize == 1000
        assert player.hand == Hand([])
        assert player.folded is False
        assert player.allIn is False
        assert player.betThisStreet == 0
        assert player.totalBetThisHand == 0
        assert player.actedThisStreet is False

    def test_commit_chips_under_stack(self):
        player = Player(0, 1000)
        committed = player.commitChips(100)
        assert committed == 100
        assert player.stackSize == 900
        assert player.betThisStreet == 100
        assert player.totalBetThisHand == 100
        assert player.allIn is False

    def test_commit_chips_accumulates_across_calls(self):
        player = Player(0, 1000)
        player.commitChips(100)
        player.commitChips(50)
        assert player.stackSize == 850
        assert player.betThisStreet == 150
        assert player.totalBetThisHand == 150

    def test_commit_chips_caps_at_stack_and_sets_all_in(self):
        player = Player(0, 300)
        committed = player.commitChips(500)
        assert committed == 300
        assert player.stackSize == 0
        assert player.betThisStreet == 300
        assert player.totalBetThisHand == 300
        assert player.allIn is True

    def test_reset_for_street_keeps_total_but_clears_street_bet(self):
        player = Player(0, 1000)
        player.commitChips(100)
        player.actedThisStreet = True
        player.resetForStreet()
        assert player.betThisStreet == 0
        assert player.totalBetThisHand == 100
        assert player.actedThisStreet is False

    def test_reset_for_hand_clears_everything(self):
        player = Player(0, 1000)
        player.hand.append(Card(ACE, SPADE))
        player.commitChips(100)
        player.folded = True
        player.actedThisStreet = True
        player.resetForHand()
        assert player.hand == Hand([])
        assert player.folded is False
        assert player.allIn is False
        assert player.betThisStreet == 0
        assert player.totalBetThisHand == 0
        assert player.actedThisStreet is False
        assert player.stackSize == 900
