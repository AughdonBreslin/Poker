import select
import socket
import tempfile
import threading
import time

import protocol as proto
from server import PokerServer

# stack == bb means the big blind alone exhausts a full stack, so the big
# blind seat is already all-in the instant blinds are posted. The small
# blind then only has fold/call available (raise is illegal against an
# all-in opponent), and this suite's driver always calls when check isn't
# offered, so every hand played with these numbers runs straight to
# showdown for the full stack. A tied board just reposts the same
# all-in next hand, so looping until a bust occurs terminates quickly.
STACK = 100
SB = 50
BB = 100


def _start_server(sitout_duration=300, in_hand_timeout=30):
    server = PokerServer('localhost', 0, stack=STACK, sb=SB, bb=BB,
                          sitout_duration=sitout_duration, data_dir=tempfile.mkdtemp(),
                          in_hand_timeout=in_hand_timeout)
    threading.Thread(target=server.start, daemon=True).start()
    deadline = time.time() + 5
    while server.port == 0 and time.time() < deadline:
        time.sleep(0.05)
    return server


def _connect_and_join(port, username, token=None):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect(('localhost', port))
    sock.sendall(proto.encode(proto.join(username, token)))
    return sock


def _read_one(sock, buffers, timeout):
    deadline = time.time() + timeout
    while b"\n" not in buffers[sock]:
        remaining = max(0, deadline - time.time())
        if remaining == 0:
            raise TimeoutError("no message received in time")
        readable, _, _ = select.select([sock], [], [], remaining)
        if not readable:
            raise TimeoutError("no message received in time")
        chunk = sock.recv(4096)
        if not chunk:
            raise ConnectionError("socket closed")
        buffers[sock] += chunk
    line, buffers[sock] = buffers[sock].split(b"\n", 1)
    return proto.decode(line)


def _read_until(sock, buffers, msgType, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        message = _read_one(sock, buffers, deadline - time.time())
        if message['type'] == msgType:
            return message
    raise TimeoutError(f"never received a '{msgType}' message")


def _drive_hand_to_result(sockets, buffers, timeout=10):
    """sockets: dict of seat index -> live socket. Auto-checks/calls for
    whichever seat is to act (never raises), and returns the hand_result
    message once the hand completes."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        readable, _, _ = select.select(list(sockets.values()), [], [], 1)
        for sock in readable:
            chunk = sock.recv(4096)
            if chunk:
                buffers[sock] += chunk
        for seatIndex, sock in sockets.items():
            while b"\n" in buffers[sock]:
                line, buffers[sock] = buffers[sock].split(b"\n", 1)
                message = proto.decode(line)
                if message['type'] == 'state' and message['to_act'] == seatIndex and message['stacks'][seatIndex] > 0:
                    action = 'check' if 'check' in message['legal_actions'] else 'call'
                    sock.sendall(proto.encode(proto.action(action)))
                elif message['type'] == 'hand_result':
                    return message
    raise TimeoutError("hand did not complete in time")


def _play_until_bust(sockets, buffers, max_hands=6):
    """Drives hands (each is a forced all-in given STACK == BB) until one
    seat's stack hits 0. Returns (bustedSeatIndex, winnerSeatIndex, result)."""
    for _ in range(max_hands):
        result = _drive_hand_to_result(sockets, buffers)
        stacks = result['stacks']
        if 0 in stacks:
            bustedSeat = stacks.index(0)
            return bustedSeat, 1 - bustedSeat, result
    raise AssertionError(f"no bust after {max_hands} hands (stacks kept: {result['stacks']})")


class TestBustScenariosIntegration:
    def _join_both(self, server, usernameA='alice', usernameB='bob'):
        buffers = {}
        sockA = _connect_and_join(server.port, usernameA)
        buffers[sockA] = b""
        welcomeA = _read_one(sockA, buffers, 5)
        sockB = _connect_and_join(server.port, usernameB)
        buffers[sockB] = b""
        welcomeB = _read_one(sockB, buffers, 5)

        sockets = {welcomeA['seat']: sockA, welcomeB['seat']: sockB}
        tokens = {welcomeA['seat']: welcomeA['token'], welcomeB['seat']: welcomeB['token']}
        usernames = {welcomeA['seat']: usernameA, welcomeB['seat']: usernameB}
        assert set(sockets.keys()) == {0, 1}
        return sockets, buffers, tokens, usernames

    def test_bust_then_rebuy_next_hand_starts_normally(self):
        server = _start_server()
        sockets, buffers, tokens, usernames = self._join_both(server)

        bustedSeat, winnerSeat, bustResult = _play_until_bust(sockets, buffers)
        bustedSock = sockets[bustedSeat]
        winnerSock = sockets[winnerSeat]
        # Chips already on the table are conserved by every hand; a rebuy is
        # the only thing that adds fresh money, so the running total only
        # grows when we see a "Rebuy"/fresh-join buy-in happen.
        expectedTotal = sum(bustResult['stacks'])

        sitMsg = _read_until(bustedSock, buffers, 'sitting_out', 5)
        assert sitMsg['reason'] == 'bust'
        opponentSitMsg = _read_until(winnerSock, buffers, 'opponent_sitting_out', 5)
        assert opponentSitMsg['voluntary'] is False

        bustedSock.sendall(proto.encode(proto.sit_in()))
        expectedTotal += STACK

        # Next hand should deal both seats back in with a full stack and play
        # out normally. _drive_hand_to_result both drives and verifies this:
        # if the rebuy hadn't actually reset the busted seat's stack, chip
        # conservation against expectedTotal below would fail.
        result = _drive_hand_to_result(sockets, buffers)
        assert sum(result['stacks']) == expectedTotal
        for sock in sockets.values():
            sock.close()

    def test_bust_then_rebuy_opponent_does_not_see_stale_hand_state(self):
        # Regression test: after a rebuy, the opponent's very next 'state'
        # message must reflect the new hand (empty board, preflop), not a
        # leftover broadcast built from the just-finished hand's board/street
        # with only the stacks updated.
        #
        # This drives hands with its own self-contained loop (rather than
        # reusing _play_until_bust/_drive_hand_to_result) because hands here
        # resolve fast enough (forced all-in every time) that requiring a
        # symmetric "both sockets saw hand_result" handshake is itself racy:
        # one socket's stream can "lap" the other, so instead this just stops
        # the instant *any* socket's stream reports a bust, without waiting
        # for the other socket to independently confirm the same hand.
        server = _start_server()
        sockets, buffers, tokens, usernames = self._join_both(server)

        bustedSeat = winnerSeat = None
        deadline = time.time() + 15
        while bustedSeat is None:
            if time.time() > deadline:
                raise TimeoutError("no bust within time limit")
            readable, _, _ = select.select(list(sockets.values()), [], [], 1)
            for sock in readable:
                chunk = sock.recv(4096)
                if chunk:
                    buffers[sock] += chunk
            for seatIndex, sock in sockets.items():
                while b"\n" in buffers[sock]:
                    newlineIndex = buffers[sock].index(b"\n")
                    message = proto.decode(buffers[sock][:newlineIndex])
                    # Only ever consume state/hand_result lines here; leave
                    # anything else (sitting_out, opponent_sitting_out, ...)
                    # untouched in the buffer for the _read_until calls below,
                    # instead of silently discarding it.
                    if message['type'] not in ('state', 'hand_result'):
                        break
                    buffers[sock] = buffers[sock][newlineIndex + 1:]
                    if message['type'] == 'state' and message['to_act'] == seatIndex and message['stacks'][seatIndex] > 0:
                        action = 'check' if 'check' in message['legal_actions'] else 'call'
                        sock.sendall(proto.encode(proto.action(action)))
                    elif message['type'] == 'hand_result' and 0 in message['stacks'] and bustedSeat is None:
                        bustedSeat = message['stacks'].index(0)
                        winnerSeat = 1 - bustedSeat

        bustedSock = sockets[bustedSeat]
        winnerSock = sockets[winnerSeat]

        _read_until(bustedSock, buffers, 'sitting_out', 5)
        _read_until(winnerSock, buffers, 'opponent_sitting_out', 5)

        bustedSock.sendall(proto.encode(proto.sit_in()))

        firstState = _read_until(winnerSock, buffers, 'state', 5)
        assert firstState['street'] == 'preflop'
        assert firstState['board'] == []
        for sock in sockets.values():
            sock.close()

    def test_bust_then_quit_and_reconnect_same_player_next_hand_starts_normally(self):
        server = _start_server()
        sockets, buffers, tokens, usernames = self._join_both(server)

        bustedSeat, winnerSeat, bustResult = _play_until_bust(sockets, buffers)
        bustedSock = sockets[bustedSeat]
        winnerSock = sockets[winnerSeat]
        bustedUsername = usernames[bustedSeat]
        bustedToken = tokens[bustedSeat]
        expectedTotal = sum(bustResult['stacks'])

        _read_until(bustedSock, buffers, 'sitting_out', 5)
        _read_until(winnerSock, buffers, 'opponent_sitting_out', 5)

        bustedSock.sendall(proto.encode(proto.quit_message()))
        bustedSock.close()
        del buffers[bustedSock]

        _read_until(winnerSock, buffers, 'opponent_left', 5)

        # Same player reconnects with their saved token, same as a real
        # client restarting after `quit` (client.py never deletes the
        # token file on quit).
        newSock = _connect_and_join(server.port, bustedUsername, token=bustedToken)
        buffers[newSock] = b""
        rejoinWelcome = _read_one(newSock, buffers, 5)
        assert rejoinWelcome['seat'] == bustedSeat
        assert rejoinWelcome['token'] == bustedToken
        assert rejoinWelcome['stack'] == STACK
        expectedTotal += STACK

        sockets[bustedSeat] = newSock
        result = _drive_hand_to_result(sockets, buffers)
        assert sum(result['stacks']) == expectedTotal
        for sock in sockets.values():
            sock.close()

    def test_bust_then_quit_and_new_player_joins_next_hand_starts_normally(self):
        server = _start_server()
        sockets, buffers, tokens, usernames = self._join_both(server)

        bustedSeat, winnerSeat, bustResult = _play_until_bust(sockets, buffers)
        bustedSock = sockets[bustedSeat]
        winnerSock = sockets[winnerSeat]
        expectedTotal = sum(bustResult['stacks'])

        _read_until(bustedSock, buffers, 'sitting_out', 5)
        _read_until(winnerSock, buffers, 'opponent_sitting_out', 5)

        bustedSock.sendall(proto.encode(proto.quit_message()))
        bustedSock.close()
        del buffers[bustedSock]

        _read_until(winnerSock, buffers, 'opponent_left', 5)

        newSock = _connect_and_join(server.port, 'carol')
        buffers[newSock] = b""
        welcome = _read_one(newSock, buffers, 5)
        assert welcome['seat'] == bustedSeat
        assert welcome['stack'] == STACK
        expectedTotal += STACK

        sockets[bustedSeat] = newSock
        result = _drive_hand_to_result(sockets, buffers)
        assert sum(result['stacks']) == expectedTotal
        for sock in sockets.values():
            sock.close()
