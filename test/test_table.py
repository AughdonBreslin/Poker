from card import Card, ACE, KING, QUEEN, JACK, SPADE, HEART, DIAMOND, CLUB
from hand import Hand
from table import Table, Street


class TestTable:
    def test_table_default_size(self):
        table = Table()
        assert len(table) == 6
        assert len(table.players) == 6

    def test_table_custom_size(self):
        table = Table(4)
        assert len(table) == 4
        assert len(table.players) == 4

    def test_table_players_start_with_starting_stack(self):
        table = Table(2, startingStack=10000)
        assert table.players[0].stackSize == 10000
        assert table.players[1].stackSize == 10000

    def test_table_hands_property_reflects_players(self):
        table = Table(2)
        assert table.hands == [Hand([]), Hand([])]
        table.players[0].hand.append(Card(ACE, SPADE))
        assert table.hands[0] == Hand([Card(ACE, SPADE)])

    def test_table_construction_with_hands_kwarg(self):
        hand1 = Hand([Card(ACE, SPADE), Card(KING, SPADE)])
        hand2 = Hand([Card(QUEEN, DIAMOND), Card(JACK, CLUB)])
        table = Table(hands=[hand1, hand2])
        assert len(table) == 2
        assert table.players[0].hand == hand1
        assert table.players[1].hand == hand2
        assert table.hands == [hand1, hand2]
        assert len(table.board.deck) == 48

    def test_table_deal_to_hands(self):
        table = Table()
        table.dealToHands()
        for player in table.players:
            assert len(player.hand) == 2
        assert len(table.players) == 6

    def test_table_reset_clears_hands_not_stacks(self):
        table = Table(2, startingStack=10000)
        table.dealToHands()
        table.players[0].stackSize = 9000
        table.reset()
        for player in table.players:
            assert len(player.hand) == 0
        assert table.players[0].stackSize == 9000

    def test_table_str_uses_hands_property(self):
        table = Table(2)
        assert "P0's Hand" in str(table)
        assert "P1's Hand" in str(table)

    def test_start_new_hand_posts_blinds_and_deals(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert len(table.players[0].hand) == 2
        assert len(table.players[1].hand) == 2
        assert table.players[0].stackSize == 9950  # button posts SB
        assert table.players[1].stackSize == 9900  # other seat posts BB
        assert table.players[0].betThisStreet == 50
        assert table.players[1].betThisStreet == 100

    def test_start_new_hand_sets_preflop_turn_order(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.street == Street.PREFLOP
        assert table.toAct == table.button
        assert table.currentBet == 100
        assert table.lastRaiseSize == 100

    def test_start_new_hand_moves_button_on_subsequent_hands(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        firstButton = table.button
        table.startNewHand()
        assert table.button == (firstButton + 1) % 2

    def test_start_new_hand_first_call_does_not_move_button(self):
        table = Table(2, buttonPosition=1, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.button == 1

    def test_start_new_hand_resets_previous_hand_state(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.players[0].folded = True
        table.startNewHand()
        assert table.players[0].folded is False
        assert len(table.players[0].hand) == 2
