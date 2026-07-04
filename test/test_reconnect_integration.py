import select
import socket
import tempfile
import threading
import time

import protocol as proto
from server import PokerServer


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


class TestReconnectIntegration:
    def test_disconnect_autofold_sitout_then_reconnect(self):
        server = PokerServer('localhost', 0, stack=10000, sb=50, bb=100,
                              sitout_duration=2, data_dir=tempfile.mkdtemp(), in_hand_timeout=1)
        threading.Thread(target=server.start, daemon=True).start()
        deadline = time.time() + 5
        while server.port == 0 and time.time() < deadline:
            time.sleep(0.05)

        buffers = {}
        sockA = _connect_and_join(server.port, 'alice')
        buffers[sockA] = b""
        welcomeA = _read_one(sockA, buffers, 5)
        sockB = _connect_and_join(server.port, 'bob')
        buffers[sockB] = b""
        welcomeB = _read_one(sockB, buffers, 5)

        seats = {welcomeA['seat']: (sockA, welcomeA['token']), welcomeB['seat']: (sockB, welcomeB['token'])}
        assert set(seats.keys()) == {0, 1}

        # Read all pre-game state messages until we get one with to_act set
        # (meaning the hand has started and we know who acts first).
        actingSeatIndex = None
        while actingSeatIndex is None:
            message = _read_one(sockA, buffers, 10)
            if message['type'] == 'state' and message['to_act'] is not None:
                actingSeatIndex = message['to_act']

        disconnectingSock, disconnectingToken = seats[actingSeatIndex]
        stayingSock, _ = seats[1 - actingSeatIndex]

        disconnectingSock.close()

        disconnectMsg = _read_until(stayingSock, buffers, 'opponent_disconnected', 5)
        assert disconnectMsg['timeout'] == 1

        sitoutMsg = _read_until(stayingSock, buffers, 'opponent_sitting_out', 5)
        assert sitoutMsg['voluntary'] is False
        assert sitoutMsg['time_remaining'] == 2

        # Reconnect within the sit-out window using the saved token.
        newSock = _connect_and_join(server.port, 'alice', token=disconnectingToken)
        buffers[newSock] = b""
        rejoinWelcome = _read_one(newSock, buffers, 5)
        assert rejoinWelcome['seat'] == actingSeatIndex
        assert rejoinWelcome['token'] == disconnectingToken

        resumedState = _read_until(stayingSock, buffers, 'state', 5)
        assert resumedState is not None
