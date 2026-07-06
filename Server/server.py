import argparse
import os
import queue
import secrets
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

import protocol as proto
from accounts import AccountStore
from hand_log import HandLogger
from table import Table

IN_HAND_DISCONNECT_TIMEOUT = 30
DEFAULT_SITOUT_DURATION = 300


class Seat:
    def __init__(self, index):
        self.index = index
        self.username = None
        self.token = None
        self.conn = None
        self.status = 'EMPTY'
        self.pending_sit_out = None
        self.deadline = None


class PokerServer:
    def __init__(self, host, port, stack, sb, bb, sitout_duration, data_dir,
                 in_hand_timeout=IN_HAND_DISCONNECT_TIMEOUT):
        self.host = host
        self.port = port
        self.stack = stack
        self.sb = sb
        self.bb = bb
        self.sitout_duration = sitout_duration
        self.in_hand_timeout = in_hand_timeout
        self.table = Table(2, startingStack=stack, smallBlind=sb, bigBlind=bb)
        self.accounts = AccountStore(os.path.join(data_dir, 'accounts.json'))
        self.hand_log = HandLogger(os.path.join(data_dir, 'hands', f'{int(time.time())}.jsonl'))
        self.seats = [Seat(0), Seat(1)]
        self.events = queue.Queue()
        self.lock = threading.Lock()

    def start(self):
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((self.host, self.port))
        self.port = server_socket.getsockname()[1]
        server_socket.listen(5)
        threading.Thread(target=self._accept_loop, args=(server_socket,), daemon=True).start()
        self._run_session()

    def _accept_loop(self, server_socket):
        while True:
            conn, _ = server_socket.accept()
            threading.Thread(target=self._handle_connection, args=(conn,), daemon=True).start()

    def _handle_connection(self, conn):
        buffer = b""
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    message = proto.decode(line)
                    if message['type'] == 'join':
                        self._handle_join(conn, message)
                    else:
                        seat = self._seat_for_conn(conn)
                        if seat is not None:
                            self.events.put((seat.index, message))
        except (ConnectionError, OSError):
            pass
        finally:
            seat = self._seat_for_conn(conn)
            if seat is not None and seat.conn is conn:
                self.events.put((seat.index, {'type': '_disconnected'}))

    def _seat_for_conn(self, conn):
        for seat in self.seats:
            if seat.conn is conn:
                return seat
        return None

    def _handle_join(self, conn, message):
        with self.lock:
            token = message.get('token')
            seat = next((s for s in self.seats if token is not None and s.token == token), None)
            if seat is None:
                seat = next((s for s in self.seats if s.status in ('EMPTY', 'LEFT')), None)
                if seat is None:
                    conn.sendall(proto.encode(proto.error("Table is full.")))
                    conn.close()
                    return
                seat.token = secrets.token_hex(8)
                seat.username = message['username']
                self.accounts.buy_in(seat.username, self.stack)
                self.table.players[seat.index].stackSize = self.stack
                print(f"Player joined: {seat.username} as seat {seat.index}", flush=True)
            else:
                print(f"Player reconnected: {seat.username} as seat {seat.index}")
                if self.table.players[seat.index].stackSize == 0:
                    self.accounts.buy_in(seat.username, self.stack)
                    self.table.players[seat.index].stackSize = self.stack
                    print(f"Rebuy: {seat.username} buys in for {self.stack}")
            seat.conn = conn
            seat.status = 'ACTIVE'
            seat.deadline = None
            conn.sendall(proto.encode(proto.welcome(
                seat=seat.index, token=seat.token,
                stack=self.table.players[seat.index].stackSize, sb=self.sb, bb=self.bb,
            )))
        self.events.put((seat.index, {'type': '_reconnected'}))

    def _run_session(self):
        while True:
            if not self._wait_for_both_active():
                return
            self._apply_pending_sit_outs()
            if not all(s.status == 'ACTIVE' for s in self.seats):
                continue
            self.table.startNewHand()
            self._broadcast_state()
            self._play_hand()
            result = self.table.resolveShowdown()
            self._log_and_broadcast_result(result)
            if self._check_bust_or_left():
                return

    def _wait_for_both_active(self) -> bool:

        # Also covers the initial bootstrap wait for both seats to join: an
        # EMPTY seat blocks here the same way a SITTING_OUT one does, just
        # with no deadline (waits indefinitely for the first join).
        while not all(s.status == 'ACTIVE' for s in self.seats):
            if all(s.status == 'LEFT' for s in self.seats):
                self._end_session('all_left')
                return False
            waitingSeat = next((s for s in self.seats if s.status == 'SITTING_OUT'), None)
            timeout = None if waitingSeat is None or waitingSeat.deadline is None \
                else max(0, waitingSeat.deadline - time.time())
            try:
                seatIndex, message = self.events.get(timeout=timeout)
            except queue.Empty:
                if waitingSeat is not None:
                    self._on_deadline_elapsed(waitingSeat)
                continue
            self._handle_event(seatIndex, message)
        return True

    def _apply_pending_sit_outs(self):
        bbSeatIndex = (self.table.button + 1) % 2
        for seat in self.seats:
            if seat.pending_sit_out == 'next_hand':
                seat.pending_sit_out = None
                self._enter_sitout(seat, voluntary=True)
            elif seat.pending_sit_out == 'next_bb' and seat.index == bbSeatIndex:
                seat.pending_sit_out = None
                self._enter_sitout(seat, voluntary=True)

    def _play_hand(self):
        while not self.table.isHandComplete():
            if self.table.isBettingRoundComplete():
                self.table.advanceStreet()
                self._broadcast_state()
                continue
            self._pump_until_action_applied()

    def _pump_until_action_applied(self):
        actingSeat = self.seats[self.table.toAct]
        # Auto-check: when the acting player can only fold or check (no bet
        # to face, opponent all-in), skip waiting for input and check through.
        if self.table.legalActions(self.table.toAct) == ['fold', 'check']:
            self.table.applyAction(self.table.toAct, 'check')
            self._broadcast_state()
            return
        while True:
            timeout = None if actingSeat.deadline is None else max(0, actingSeat.deadline - time.time())
            try:
                seatIndex, message = self.events.get(timeout=timeout)
            except queue.Empty:
                self._on_deadline_elapsed(actingSeat)
                if actingSeat.status == 'LEFT' or self.table.isHandComplete():
                    return
                continue
            applied = self._handle_event(seatIndex, message)
            if applied and seatIndex == actingSeat.index:
                return
            if self.table.isHandComplete():
                return

    def _handle_event(self, seatIndex, message) -> bool:
        seat = self.seats[seatIndex]
        msgType = message['type']

        if msgType == '_disconnected':
            self._on_disconnect(seat)
        elif msgType == '_reconnected':
            self._on_reconnect(seat)
        elif msgType == 'quit':
            self._on_leave(seat, reason='quit')
        elif msgType == 'sit_out':
            self._on_voluntary_sit_out(seat, message['when'])
        elif msgType == 'sit_in':
            self._on_sit_in(seat)
        elif msgType == 'action':
            if seatIndex != self.table.toAct:
                self._send(seat, proto.error("It is not your turn."))
                return False
            try:
                self.table.applyAction(seatIndex, message['action'], message.get('amount'))
                self._broadcast_state()
                return True
            except ValueError as exc:
                self._send(seat, proto.error(str(exc)))
                return False
        return False

    def _on_disconnect(self, seat):
        seat.conn = None
        if seat.status != 'ACTIVE':
            return
        playerStillInHand = not self.table.players[seat.index].folded and not self.table.isHandComplete()
        if playerStillInHand:
            seat.status = 'DISCONNECTED_IN_HAND'
            seat.deadline = time.time() + self.in_hand_timeout
            print(f"Player disconnected: {seat.username} as seat {seat.index} "
                  f"(in hand, {self.in_hand_timeout}s to reconnect)")
            self._notify_opponent(seat, proto.opponent_disconnected(self.in_hand_timeout))
        else:
            self._on_leave(seat, reason='disconnected')

    def _on_deadline_elapsed(self, seat):
        if seat.status == 'DISCONNECTED_IN_HAND':
            self.table.players[seat.index].folded = True
            self._enter_sitout(seat, voluntary=False)
        elif seat.status == 'SITTING_OUT':
            self._on_leave(seat, reason='sitout_timeout')

    def _enter_sitout(self, seat, voluntary):
        seat.status = 'SITTING_OUT'
        seat.deadline = time.time() + self.sitout_duration
        print(f"Player sitting out: {seat.username} as seat {seat.index} "
              f"({'voluntary' if voluntary else 'forced'}, {self.sitout_duration}s to return)")
        self._notify_opponent(seat, proto.opponent_sitting_out(self.sitout_duration, voluntary=voluntary))
        self._send(seat, {
            'type': 'sitting_out', 'reason': 'bust' if not voluntary else 'manual',
            'time_remaining': self.sitout_duration,
        })

    def _on_voluntary_sit_out(self, seat, when):
        if when == 'immediately':
            if not self.table.players[seat.index].folded and not self.table.isHandComplete():
                self.table.players[seat.index].folded = True
            self._enter_sitout(seat, voluntary=True)
        else:
            seat.pending_sit_out = when

    def _on_sit_in(self, seat):
        player = self.table.players[seat.index]
        if player.stackSize == 0:
            self.accounts.buy_in(seat.username, self.stack)
            player.stackSize = self.stack
            player.totalBetThisHand = 0
            print(f"Rebuy: {seat.username} buys in for {self.stack}")
        seat.status = 'ACTIVE'
        seat.deadline = None
        seat.pending_sit_out = None

    def _on_reconnect(self, seat):
        self._broadcast_state()

    def _on_leave(self, seat, reason):
        if seat.status == 'LEFT':
            return
        print(f"Player left: {seat.username} as seat {seat.index} ({reason})")
        seat.status = 'LEFT'
        player = self.table.players[seat.index]
        if not player.folded and not self.table.isHandComplete():
            player.folded = True
        self._notify_opponent(seat, proto.opponent_left(reason))

    def _check_bust_or_left(self):
        if all(s.status == 'LEFT' for s in self.seats):
            self._end_session('all_left')
            return True
        for seat in self.seats:
            if self.table.players[seat.index].stackSize == 0 and seat.status == 'ACTIVE':
                print(f"Bust: {seat.username} is out of chips")
                self._enter_sitout(seat, voluntary=False)
        return False

    def _end_session(self, reason):
        finalStacks = [p.stackSize for p in self.table.players]
        for seat in self.seats:
            if seat.username is not None:
                self.accounts.cash_out(seat.username, self.table.players[seat.index].stackSize)
        message = proto.session_end(reason, finalStacks)
        for seat in self.seats:
            self._send(seat, message)

    def _notify_opponent(self, seat, message):
        self._send(self.seats[1 - seat.index], message)

    def _send(self, seat, message):
        if seat.conn is None:
            return
        try:
            seat.conn.sendall(proto.encode(message))
        except OSError:
            pass

    def _broadcast_state(self):
        for seat in self.seats:
            if seat.conn is None:
                continue
            toAct = self.table.toAct
            message = proto.state(
                street=self.table.street.name.lower() if self.table.street else None,
                board=[str(c) for c in self.table.board.board],
                pot=sum(p.totalBetThisHand for p in self.table.players),
                to_act=toAct,
                stacks=[p.stackSize for p in self.table.players],
                current_bet=self.table.currentBet,
                call_amount=self.table.callAmount(toAct) if toAct is not None else 0,
                legal_actions=self.table.legalActions(toAct) if toAct is not None else [],
                hole_cards=[str(c) for c in self.table.players[seat.index].hand.hand],
                bets=[p.betThisStreet for p in self.table.players],
            )
            self._send(seat, message)

    def _log_and_broadcast_result(self, result):
        record = {
            'hand_number': self.table.handNumber,
            'board': [str(c) for c in self.table.board.board],
            'hole_cards': {str(p.number): [str(c) for c in p.hand.hand] for p in self.table.players},
            'winners': result['winners'],
            'pot': result['pot'],
            'stacks': [p.stackSize for p in self.table.players],
        }
        self.hand_log.log_hand(record)
        message = proto.hand_result(
            board=record['board'], hole_cards=record['hole_cards'],
            winners=result['winners'], pot=result['pot'], stacks=record['stacks'],
        )
        for seat in self.seats:
            self._send(seat, message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=12345)
    parser.add_argument('--stack', type=int, default=100)
    parser.add_argument('--sb', type=float, default=0.5)
    parser.add_argument('--bb', type=float, default=1)
    parser.add_argument('--sitout-duration', type=int, default=DEFAULT_SITOUT_DURATION)
    parser.add_argument('--data-dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'))
    args = parser.parse_args()

    server = PokerServer(args.host, args.port, args.stack, args.sb, args.bb, args.sitout_duration, args.data_dir)
    server.start()


if __name__ == '__main__':
    main()
