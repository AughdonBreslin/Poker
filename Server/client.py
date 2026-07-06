import json
import os
import select
import socket
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

import protocol as proto

TOKEN_DIR = os.path.dirname(os.path.abspath(__file__))


class PokerClient:
    def __init__(self, host, port, username):
        self.host = host
        self.port = port
        self.username = username
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.seat = None
        self.buffer = b""
        self.legal_actions = []
        self.call_amount = 0

    def _token_path(self):
        return os.path.join(TOKEN_DIR, f'.session_token.{self.username}.json')

    def _load_token(self):
        path = self._token_path()
        if os.path.exists(path):
            with open(path) as f:
                data = json.load(f)
            if data.get('host') == self.host and data.get('port') == self.port:
                return data.get('token')
        return None

    def _save_token(self, token):
        with open(self._token_path(), 'w') as f:
            json.dump({'host': self.host, 'port': self.port, 'token': token}, f)

    def connect(self):
        self.sock.connect((self.host, self.port))
        token = self._load_token()
        self.sock.sendall(proto.encode(proto.join(self.username, token)))
        message = self._read_message()
        if message['type'] == 'error':
            print(f"Could not join: {message['message']}")
            sys.exit(1)
        self.seat = message['seat']
        self._save_token(message['token'])
        print(f"Joined as seat {self.seat} with stack {message['stack']} (blinds {message['sb']}/{message['bb']})")

    def _read_message(self):
        while b"\n" not in self.buffer:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("Server closed the connection.")
            self.buffer += chunk
        return self._pop_message()

    def _pop_message(self):
        line, self.buffer = self.buffer.split(b"\n", 1)
        return proto.decode(line)

    def _handle_readable_socket(self):
        # A single socket-readable wakeup can carry several messages
        # coalesced into one recv() (e.g. state broadcasts for an all-in
        # runout followed by hand_result and sitting_out, all sent with no
        # real decision point in between). Drain every complete message
        # already in the buffer, not just the first, or a later one sits
        # unprocessed until unrelated future bytes happen to arrive.
        self._handle_message(self._read_message())
        while b"\n" in self.buffer:
            self._handle_message(self._pop_message())

    def run(self):
        self.connect()
        while True:
            readable, _, _ = select.select([self.sock, sys.stdin], [], [])
            if self.sock in readable:
                self._handle_readable_socket()
            if sys.stdin in readable:
                self._handle_stdin_line(sys.stdin.readline())

    def _handle_stdin_line(self, line):
        parts = line.strip().lower().split()
        if not parts:
            return
        verb = parts[0]
        if verb == 'quit':
            self.sock.sendall(proto.encode(proto.quit_message()))
            print("You left the table.")
            sys.exit(0)
        elif verb == 'sitout':
            when = parts[1] if len(parts) > 1 else 'immediately'
            self.sock.sendall(proto.encode(proto.sit_out(when)))
        elif verb == 'sitin':
            self.sock.sendall(proto.encode(proto.sit_in()))
        elif verb in self.legal_actions:
            amount = float(parts[1]) if verb == 'raise' and len(parts) > 1 else None
            self.sock.sendall(proto.encode(proto.action(verb, amount)))
        else:
            print(f"Unrecognized command: {' '.join(parts)}")

    def _handle_message(self, message):
        msgType = message['type']
        if msgType == 'state':
            self._render_state(message)
            if message['to_act'] == self.seat:
                self.legal_actions = message['legal_actions']
                self.call_amount = message['call_amount']
                prompt = f"Your turn. Legal actions: {', '.join(self.legal_actions)}"
                if 'call' in self.legal_actions:
                    prompt += f" (call amount: {self.call_amount})"
                print(prompt)
            else:
                self.legal_actions = []
        elif msgType == 'hand_result':
            self._render_hand_result(message)
        elif msgType == 'opponent_disconnected':
            print(f"Opponent disconnected. Waiting up to {message['timeout']}s for them to reconnect...")
        elif msgType == 'opponent_sitting_out':
            kind = "voluntarily" if message['voluntary'] else "after disconnecting"
            print(f"Opponent is sitting out ({kind}). Table paused for up to {message['time_remaining']}s.")
        elif msgType == 'sitting_out':
            reason = "bust" if message['reason'] == 'bust' else 'manual'
            print(f"You've been sat out ({reason}). Type 'sitin' to rebuy and rejoin.")
        elif msgType == 'opponent_left':
            print(f"Opponent left the table ({message['reason']}).")
        elif msgType == 'session_end':
            print(f"Session ended: {message['reason']}. Final stacks: {message['final_stacks']}")
            sys.exit(0)
        elif msgType == 'error':
            print(f"Error: {message['message']}")

    def _render_state(self, message):
        print()
        bets = message['bets']
        print(f"Street: {message['street']}  Board: {' '.join(message['board']) or '(none)'}  Pot: {message['pot']}")
        print(f"Bets this street: P0={bets[0]} P1={bets[1]}")
        print(f"Stacks: P0={message['stacks'][0]} P1={message['stacks'][1]}")
        print(f"Your hand: {' '.join(message['hole_cards'])}")

    def _render_hand_result(self, message):
        print(f"Showdown -- board: {' '.join(message['board'])}")
        for seatNumber, cards in message['hole_cards'].items():
            print(f"  P{seatNumber}: {' '.join(cards)}")
        print(f"Winner(s): {message['winners']}  Pot: {message['pot']}")
        print(f"Stacks: P0={message['stacks'][0]} P1={message['stacks'][1]}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python client.py <username> [host] [port]")
        sys.exit(1)
    username = sys.argv[1]
    host = sys.argv[2] if len(sys.argv) > 2 else 'localhost'
    port = int(sys.argv[3]) if len(sys.argv) > 3 else 12345
    PokerClient(host, port, username).run()


if __name__ == '__main__':
    main()
