import protocol as proto
from client import PokerClient


class TestClientMessageDraining:
    def test_handles_all_buffered_messages_from_one_readable_wakeup(self):
        # Regression test: when the server sends several messages back to
        # back (e.g. state broadcasts for flop/turn/river plus hand_result
        # and sitting_out, all fired with no real decision point in between
        # once both players are all-in), they can arrive coalesced into a
        # single recv() chunk. The client must process all of them from one
        # socket-readable wakeup, not just the first, or the player gets
        # stuck looking at a stale/incomplete state forever.
        client = PokerClient('localhost', 0, 'bob')
        client.seat = 1

        stale = proto.state(
            street='flop', board=['2h', '3h', '4h'], pot=400, to_act=1,
            stacks=[0, 0], current_bet=0, call_amount=0,
            legal_actions=['fold', 'check'],
        )
        fresh = proto.hand_result(
            board=['2h', '3h', '4h', '9c', 'Ks'], hole_cards={'0': ['Ah', 'Kd'], '1': ['2c', '3d']},
            winners=[0], pot=400, stacks=[400, 0],
        )
        client.buffer = proto.encode(stale) + proto.encode(fresh)

        client._handle_readable_socket()

        assert client.buffer == b""
        assert client.legal_actions == ['fold', 'check']

    def test_second_coalesced_message_is_actually_rendered(self, capsys):
        client = PokerClient('localhost', 0, 'bob')
        client.seat = 1

        stale = proto.state(
            street='flop', board=['2h', '3h', '4h'], pot=400, to_act=1,
            stacks=[0, 0], current_bet=0, call_amount=0,
            legal_actions=['fold', 'check'],
        )
        fresh = proto.hand_result(
            board=['2h', '3h', '4h', '9c', 'Ks'], hole_cards={'0': ['Ah', 'Kd'], '1': ['2c', '3d']},
            winners=[0], pot=400, stacks=[400, 0],
        )
        client.buffer = proto.encode(stale) + proto.encode(fresh)

        client._handle_readable_socket()

        # _render_hand_result only runs if the hand_result message actually
        # got handled -- proof the second, coalesced message wasn't dropped.
        assert "Showdown" in capsys.readouterr().out
