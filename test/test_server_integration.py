import select
import socket
import tempfile
import threading
import time

import protocol as proto
from server import PokerServer


def _connect_and_join(port, username):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect(('localhost', port))
    sock.sendall(proto.encode(proto.join(username)))
    return sock


class TestServerIntegration:
    def test_full_hand_happy_path(self):
        server = PokerServer('localhost', 0, stack=10000, sb=50, bb=100,
                              sitout_duration=300, data_dir=tempfile.mkdtemp())
        threading.Thread(target=server.start, daemon=True).start()

        deadline = time.time() + 5
        while server.port == 0 and time.time() < deadline:
            time.sleep(0.05)

        sock0 = _connect_and_join(server.port, 'alice')
        sock1 = _connect_and_join(server.port, 'bob')
        buffers = {sock0: b"", sock1: b""}

        def try_read(sock):
            if b"\n" not in buffers[sock]:
                return None
            line, buffers[sock] = buffers[sock].split(b"\n", 1)
            return proto.decode(line)

        def fill_buffers(sockets, timeout):
            readable, _, _ = select.select(sockets, [], [], timeout)
            for sock in readable:
                chunk = sock.recv(4096)
                if chunk:
                    buffers[sock] += chunk

        welcome0 = None
        while welcome0 is None:
            fill_buffers([sock0], 5)
            welcome0 = try_read(sock0)
        welcome1 = None
        while welcome1 is None:
            fill_buffers([sock1], 5)
            welcome1 = try_read(sock1)

        seatFor = {sock0: welcome0['seat'], sock1: welcome1['seat']}
        assert set(seatFor.values()) == {0, 1}

        handResult = None
        deadline = time.time() + 10
        while handResult is None and time.time() < deadline:
            pending = [s for s in (sock0, sock1) if b"\n" in buffers[s]]
            if not pending:
                fill_buffers([sock0, sock1], 1)
                pending = [s for s in (sock0, sock1) if b"\n" in buffers[s]]
            for sock in pending:
                message = try_read(sock)
                if message is None:
                    continue
                if message['type'] == 'state' and message['to_act'] == seatFor[sock]:
                    action = 'check' if 'check' in message['legal_actions'] else 'call'
                    sock.sendall(proto.encode(proto.action(action)))
                elif message['type'] == 'hand_result':
                    handResult = message

        assert handResult is not None
        assert sum(handResult['stacks']) == 20000
