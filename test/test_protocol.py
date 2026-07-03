import protocol as p


class TestProtocol:
    def test_encode_decode_roundtrip(self):
        message = p.welcome(seat=0, token="abc123", stack=10000, sb=50, bb=100)
        line = p.encode(message)
        assert line.endswith(b"\n")
        assert p.decode(line) == message

    def test_join_with_no_token(self):
        message = p.join(username="audie")
        assert message == {"type": "join", "username": "audie", "token": None}

    def test_join_with_token(self):
        message = p.join(username="audie", token="abc123")
        assert message["token"] == "abc123"

    def test_state_message_shape(self):
        message = p.state(
            street="preflop", board=[], pot=150, to_act=0,
            stacks=[9950, 9900], current_bet=100, call_amount=50,
            legal_actions=["fold", "call", "raise"],
        )
        assert message["type"] == "state"
        assert message["legal_actions"] == ["fold", "call", "raise"]

    def test_action_message_with_amount(self):
        message = p.action("raise", amount=300)
        assert message == {"type": "action", "action": "raise", "amount": 300}

    def test_action_message_without_amount(self):
        message = p.action("fold")
        assert message == {"type": "action", "action": "fold", "amount": None}

    def test_error_message(self):
        assert p.error("not your turn") == {"type": "error", "message": "not your turn"}

    def test_sit_out_and_sit_in(self):
        assert p.sit_out("next_bb") == {"type": "sit_out", "when": "next_bb"}
        assert p.sit_in() == {"type": "sit_in"}

    def test_quit_message(self):
        assert p.quit_message() == {"type": "quit"}

    def test_opponent_status_messages(self):
        assert p.opponent_disconnected(30) == {"type": "opponent_disconnected", "timeout": 30}
        assert p.opponent_sitting_out(120, True) == {
            "type": "opponent_sitting_out", "time_remaining": 120, "voluntary": True,
        }
        assert p.opponent_left("quit") == {"type": "opponent_left", "reason": "quit"}

    def test_session_end_message(self):
        message = p.session_end("bust", [0, 20000])
        assert message == {"type": "session_end", "reason": "bust", "final_stacks": [0, 20000]}

    def test_hand_result_message(self):
        message = p.hand_result(
            board=["Kd", "7h", "3s", "9c", "4d"],
            hole_cards={"0": ["As", "Ah"], "1": ["2c", "2d"]},
            winners=[0], pot=600, stacks=[10300, 0],
        )
        assert message["winners"] == [0]
        assert message["hole_cards"]["0"] == ["As", "Ah"]
