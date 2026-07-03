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

    def test_legal_actions_facing_blind_preflop(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.legalActions(table.button) == ['fold', 'call', 'raise']

    def test_legal_actions_no_bet_to_face(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        bb = (table.button + 1) % 2
        assert 'check' in table.legalActions(bb)
        assert 'call' not in table.legalActions(bb)

    def test_call_amount(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        assert table.callAmount(table.button) == 50

    def test_apply_action_out_of_turn_raises(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        bb = (table.button + 1) % 2
        try:
            table.applyAction(bb, 'check')
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_apply_action_illegal_action_raises(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        try:
            table.applyAction(table.button, 'check')
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_apply_action_fold(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'fold')
        assert table.players[table.button].folded is True

    def test_apply_action_call_matches_bet_and_flips_turn(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        assert table.players[button].stackSize == 9900
        assert table.players[button].betThisStreet == 100
        assert table.toAct == bb

    def test_apply_action_check(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        assert table.players[bb].actedThisStreet is True

    def test_apply_action_raise_updates_state_and_reopens_opponent(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 300)
        assert table.players[button].betThisStreet == 300
        assert table.players[button].stackSize == 9700
        assert table.currentBet == 300
        assert table.lastRaiseSize == 200  # raised by 200 over the 100 bb
        assert table.toAct == bb
        assert table.players[bb].actedThisStreet is False

    def test_apply_action_raise_below_min_raises_value_error(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        try:
            table.applyAction(button, 'raise', 150)  # min raise-to is 200 (100 + 100)
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_apply_action_raise_above_stack_raises_value_error(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        try:
            table.applyAction(button, 'raise', 20000)
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_all_in_for_less_caps_raise_minimum(self):
        table = Table(2, startingStack=250, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        table.applyAction(button, 'raise', 250)  # shoves for less than a full min-raise (200 -> would be 300)
        assert table.players[button].stackSize == 0
        assert table.players[button].allIn is True

    def test_facing_all_in_only_fold_or_call_legal(self):
        table = Table(2, startingStack=250, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 250)
        assert table.legalActions(bb) == ['fold', 'call']

    def test_second_raise_must_be_at_least_previous_raise_size(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 300)  # raise size 200, currentBet 300
        try:
            table.applyAction(bb, 'raise', 450)  # min raise-to is 300 + 200 = 500
            assert False, "expected ValueError"
        except ValueError:
            pass
        table.applyAction(bb, 'raise', 500)
        assert table.currentBet == 500

    def test_betting_round_not_complete_after_only_sb_calls(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        assert table.isBettingRoundComplete() is False

    def test_betting_round_complete_after_bb_checks_option(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        assert table.isBettingRoundComplete() is True

    def test_betting_round_complete_when_one_player_folded(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'fold')
        assert table.isBettingRoundComplete() is True

    def test_betting_round_complete_when_all_active_players_all_in(self):
        table = Table(2, startingStack=250, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 250)
        table.applyAction(bb, 'call')
        assert table.isBettingRoundComplete() is True

    def test_advance_street_deals_flop_and_resets_first_to_act(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        table.advanceStreet()
        assert table.street == Street.FLOP
        assert len(table.board.board) == 3
        assert table.toAct == bb
        assert table.currentBet == 0
        assert table.players[button].betThisStreet == 0
        assert table.players[bb].betThisStreet == 0

    def test_advance_street_turn_then_river_deals_one_card_each(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        table.applyAction((table.button + 1) % 2, 'check')
        table.advanceStreet()
        assert len(table.board.board) == 3
        table.advanceStreet()
        assert table.street == Street.TURN
        assert len(table.board.board) == 4
        table.advanceStreet()
        assert table.street == Street.RIVER
        assert len(table.board.board) == 5

    def test_advance_street_past_river_raises(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.advanceStreet()
        table.advanceStreet()
        table.advanceStreet()
        try:
            table.advanceStreet()
            assert False, "expected ValueError"
        except ValueError:
            pass

    def test_hand_complete_when_one_player_folded(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'fold')
        assert table.isHandComplete() is True

    def test_hand_not_complete_mid_streets(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        table.applyAction(table.button, 'call')
        table.applyAction((table.button + 1) % 2, 'check')
        assert table.isHandComplete() is False

    def test_hand_complete_after_river_betting_closes(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'call')
        table.applyAction(bb, 'check')
        table.advanceStreet()
        table.applyAction(table.toAct, 'check')
        table.applyAction(table.toAct, 'check')
        table.advanceStreet()
        table.applyAction(table.toAct, 'check')
        table.applyAction(table.toAct, 'check')
        table.advanceStreet()
        table.applyAction(table.toAct, 'check')
        table.applyAction(table.toAct, 'check')
        assert table.isHandComplete() is True

    def test_resolve_showdown_awards_pot_to_sole_remaining_player_on_fold(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'fold')
        result = table.resolveShowdown()
        assert result['winners'] == [bb]
        assert result['pot'] == 100
        assert table.players[bb].stackSize == 10050
        assert table.players[button].stackSize == 9950

    def test_resolve_showdown_reports_matched_pot_on_walk_seat1_folds(self):
        # Mirror of the walk test above with seats swapped: player 1 is the
        # small blind who folds with no raise ever happening, player 0 is
        # the big blind. The blind-size gap (50 vs 100) is uniformly treated
        # as unmatched excess and refunded by _returnUncalledExcess before
        # the pot is computed, so the reported pot is the matched amount
        # (100), not the full posted total (150). Final stacks are
        # unaffected by this either way, since the sole winner nets the same
        # total whether the excess is refunded first or awarded as part of
        # an undivided pot. Confirms the refund applies on this side too,
        # not just when player 0 is the folder.
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100, buttonPosition=1)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'fold')
        result = table.resolveShowdown()
        assert result['winners'] == [bb]
        assert result['pot'] == 100
        assert table.players[bb].stackSize == 10050
        assert table.players[button].stackSize == 9950

    def test_resolve_showdown_returns_uncalled_excess_on_fold(self):
        table = Table(2, startingStack=10000, smallBlind=50, bigBlind=100)
        table.startNewHand()
        button = table.button
        bb = (button + 1) % 2
        table.applyAction(button, 'raise', 1000)
        table.applyAction(bb, 'fold')
        result = table.resolveShowdown()
        assert result['pot'] == 200  # both players' matched amounts (100+100 after excess returned)
        assert table.players[button].stackSize == 10100  # 9000 (after raise) + 900 (excess) + 200 (pot)

    def test_resolve_showdown_returns_uncalled_excess_on_all_in_for_less(self):
        # Deterministic hands/board (bypassing startNewHand's random deal) so the
        # winner and every stack size are exactly predictable.
        table = Table(
            hands=[Hand('AsAh'), Hand('2c2d')],
            board=[Card('Kd'), Card('7h'), Card('3s'), Card('9c'), Card('4d')],
            startingStack=10000, smallBlind=50, bigBlind=100,
        )
        table.players[1].stackSize = 300  # short stack
        table.street = Street.PREFLOP
        table.lastRaiseSize = table.bigBlind
        table._postBlinds()
        table.applyAction(0, 'raise', 2000)
        table.applyAction(1, 'call')
        assert table.players[1].stackSize == 0
        assert table.players[0].totalBetThisHand == 2000
        result = table.resolveShowdown()
        assert table.players[0].totalBetThisHand == 300  # excess 1700 returned before payout
        assert result['winners'] == [0]  # pocket aces beats pocket twos on this board
        assert result['pot'] == 600
        assert table.players[0].stackSize == 10300
        assert table.players[1].stackSize == 0

    def test_resolve_showdown_returns_uncalled_excess_on_all_in_for_less_seat1_overbets(self):
        # Mirror of the test above with seats swapped: player 1 is the big
        # stack who raises, player 0 is the short stack who calls all-in for
        # less. Confirms _returnUncalledExcess credits p1, not just p0.
        table = Table(
            hands=[Hand('2c2d'), Hand('AsAh')],
            board=[Card('Kd'), Card('7h'), Card('3s'), Card('9c'), Card('4d')],
            startingStack=10000, smallBlind=50, bigBlind=100,
            buttonPosition=1,
        )
        table.players[0].stackSize = 300  # short stack
        table.street = Street.PREFLOP
        table.lastRaiseSize = table.bigBlind
        table._postBlinds()
        table.applyAction(1, 'raise', 2000)
        table.applyAction(0, 'call')
        assert table.players[0].stackSize == 0
        assert table.players[1].totalBetThisHand == 2000
        result = table.resolveShowdown()
        assert table.players[1].totalBetThisHand == 300  # excess 1700 returned before payout
        assert result['winners'] == [1]  # pocket aces beats pocket twos on this board
        assert result['pot'] == 600
        assert table.players[1].stackSize == 10300
        assert table.players[0].stackSize == 0

    def test_resolve_showdown_returns_uncalled_excess_on_short_stack_call_vs_raw_blind(self):
        # Regression test: a short-stacked player who *calls* (not raises)
        # but can't fully cover the raw big blind must still get an excess
        # refund to the opponent. Previously _returnUncalledExcess gated
        # both refund branches on totalBetThisHand > bigBlind to avoid a
        # false-positive refund on a walk; that gate incorrectly skipped
        # this case too, since the big blind's own total (100) never
        # exceeds bigBlind (100) even though a genuine unmatched excess
        # exists. p0 starts with only 70 total chips (50 SB + 20 more), p1
        # posts BB=100 and never raises. p0 calls, going all-in for 70
        # (20 more on top of the 50 SB already posted). p1's un-matched 30
        # chips should be returned to p1 before the pot is computed.
        table = Table(
            hands=[Hand('AsAh'), Hand('2c2d')],
            board=[Card('Kd'), Card('7h'), Card('3s'), Card('9c'), Card('4d')],
            startingStack=10000, smallBlind=50, bigBlind=100,
        )
        table.players[0].stackSize = 70  # short stack, can't cover the raw BB
        table.street = Street.PREFLOP
        table.lastRaiseSize = table.bigBlind
        table._postBlinds()
        table.applyAction(0, 'call')  # all-in for 70 total (50 SB + 20 more)
        result = table.resolveShowdown()
        # Chip conservation: 140 + 9930 == 70 + 10000 == 10070.
        assert table.players[0].stackSize == 140
        assert table.players[1].stackSize == 9930
        assert result['pot'] == 140
        assert result['winners'] == [0]  # pocket aces beats pocket twos on this board

    def test_resolve_showdown_splits_pot_on_tie(self):
        # Board itself is a royal flush, so both hole cards are irrelevant and
        # the two hands are guaranteed to tie exactly.
        table = Table(
            hands=[Hand('2c3d'), Hand('4s5c')],
            board=[Card('Ah'), Card('Kh'), Card('Qh'), Card('Jh'), Card('Th')],
            startingStack=10000, smallBlind=50, bigBlind=100,
        )
        table.street = Street.PREFLOP
        table.lastRaiseSize = table.bigBlind
        table._postBlinds()
        table.applyAction(0, 'call')
        table.applyAction(1, 'check')
        result = table.resolveShowdown()
        assert set(result['winners']) == {0, 1}
        assert result['pot'] == 200
        assert table.players[0].stackSize == 10000
        assert table.players[1].stackSize == 10000
