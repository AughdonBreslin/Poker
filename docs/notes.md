# Server logic notes

Notes on how `Server/server.py` works, built up from a walkthrough. Line numbers refer to `Server/server.py` unless another file is named.

## Server flow overview

The server is a single-threaded state machine fed by a queue, with networking split off into separate threads. Networking threads only ever decode messages and push them onto `self.events`; all game logic runs on the main thread inside `_run_session`.

Seat states, per `Seat` (server.py:21-29): `EMPTY -> ACTIVE -> SITTING_OUT / DISCONNECTED_IN_HAND -> LEFT`, plus an optional `deadline` (for timeouts) and `pending_sit_out` (a queued sit-out request for next hand / next big blind).

Top-level session loop, `_run_session` (server.py:119-132):
```
loop:
  wait until both seats ACTIVE          (_wait_for_both_active)
  apply any queued sit-out requests     (_apply_pending_sit_outs)
  if not both ACTIVE anymore: retry
  start a new hand, broadcast state
  play the hand to completion            (_play_hand)
  resolve showdown, log + broadcast result
  check for bust/all-left -> maybe end session
```

Waiting for players, `_wait_for_both_active` (server.py:134-153): blocks on `events.get(timeout=...)`, where the timeout is whichever sitting-out seat's deadline is soonest, or blocks forever if a seat is just `EMPTY` waiting for a first join. On timeout it treats the sit-out as expired via `_on_deadline_elapsed`. The same loop handles both the initial "waiting for both players to connect" case and the "one player is sitting out, waiting for them to return or time out" case.

Playing a hand, `_play_hand` / `_pump_until_action_applied` (server.py:165-194): repeatedly, if the betting round is done, advance the street; otherwise pump events until the acting seat's action is actually applied. If the only legal actions are fold/check (opponent all-in, no bet to face), it auto-checks instead of waiting for client input. Within the pump, every event type is dispatched through `_handle_event` (server.py:196-222) — disconnects, reconnects, quit, sit-out/sit-in, and game actions all flow through it, but only a successfully applied action from the currently-acting seat breaks the wait loop.

Disconnect / timeout handling:
- Disconnect mid-hand while still in the hand goes to `DISCONNECTED_IN_HAND` with a 30s deadline (`in_hand_timeout`); if it elapses, the player is auto-folded and moved to sit-out.
- Disconnect when not in the hand, or after that fold, goes straight to `_on_leave` (`LEFT`).
- Voluntary sit-out can be immediate (folds the current hand) or deferred to `next_hand` / `next_bb`, applied at the top of the session loop by `_apply_pending_sit_outs`.
- Sitting out has its own deadline (`sitout_duration`, default 300s); elapsing there means `_on_leave`.
- Busting (stack hits 0) after a hand forces sit-out with the option to rebuy via `sit_in` (server.py:264-274).

Session end, `_end_session` (server.py:299-310): triggered only when both seats reach `LEFT`. Cashes out final stacks to `AccountStore` and broadcasts a `session_end` message. A `LEFT` seat can still be reclaimed by a brand-new `join` (server.py:98 matches `EMPTY` or `LEFT`), so one player leaving doesn't end the session by itself — the other player's wait loop just blocks indefinitely until a replacement joins, the remaining player also leaves, or the original player reconnects.

Broadcasting (`_broadcast_state`, `_log_and_broadcast_result`) pushes the full table view or hand result to whichever seats currently have a live connection, swallowing `OSError` for seats that are disconnected.

Console logging follows one convention throughout — `print(f"... {seat.username} as seat {seat.index} ...")` — for join, reconnect, leave, bust, rebuy, disconnect, and entering sitout. Disconnect logging was originally missing (`_on_disconnect`'s `DISCONNECTED_IN_HAND` branch only sent the opponent a network message) and was added alongside a matching log line in `_enter_sitout`, so every state transition now has a corresponding server-side log line.

## Threading model

There are two levels of thread creation.

`start()` (server.py:49-56) spawns one thread for the accept loop, then the main thread falls into `_run_session()` and never leaves until the session ends:
```python
threading.Thread(target=self._accept_loop, args=(server_socket,), daemon=True).start()
self._run_session()
```
`threading.Thread(target=..., args=...)` builds a thread object whose job, once started, is to call the target function on its own OS thread — a separate call stack running concurrently with the caller.
`.start()` actually spawns it.

`_accept_loop` (server.py:58-61) then spawns one more thread per accepted connection:
```python
while True:
    conn, _ = server_socket.accept()
    threading.Thread(target=self._handle_connection, args=(conn,), daemon=True).start()
```
`server_socket.accept()` blocks until a new TCP connection arrives.
When it returns, the loop starts a thread running `_handle_connection(conn)` for that specific connection, then immediately loops back to `accept()` for the next one.

So each client connection (e.g. alice's and bob's) gets its own thread executing `_handle_connection`, each with an independent call stack — the local `buffer` variable (server.py:64) never mixes between connections.
The only shared state is `self.events` and `self.seats`, which is why `self.lock` guards the seat-mutating parts of `_handle_join`.

All game logic itself runs on the single main thread inside `_run_session` — the `Table` object is never touched concurrently.
The event queue (`self.events`, a `queue.Queue`) is the handoff point between the per-connection reader threads and the single game-logic thread.

Why threads work here despite the GIL: each connection thread spends nearly all its time blocked in `conn.recv(4096)` (server.py:67) waiting on the kernel, which releases the GIL.
Threads blocked on I/O impose basically no CPU contention, even though only one thread's Python bytecode runs at a time — a reasonable fit for "many idle sockets, occasional bursts of data."

`daemon=True` on all of these threads means the process can exit (when `_run_session` returns) without waiting for connection threads to finish on their own; they're killed automatically.

## Binding the socket

`server_socket.bind((self.host, self.port))` (server.py:52) is the step where the OS reserves a specific address and port for this socket, so incoming connections addressed to it get delivered here.

A freshly created socket (server.py:50) isn't yet associated with any network address — it's a file descriptor the outside world can't find.
`bind()` tells the kernel "route any TCP traffic arriving at this IP and port to this socket."
`listen()` (server.py:54) then puts it into a state where it can accept incoming connection attempts, and `accept()` (server.py:60) pulls individual client connections off that queue.

Specifics that matter here:
- `self.host` defaults to `'0.0.0.0'` — binding to that address accepts connections on any of the machine's network interfaces, not just localhost, which is what lets a second machine join as a client.
- The port is what a client's `join` message needs to target.
- server.py:53, `self.port = server_socket.getsockname()[1]`, reads back the actual port the kernel assigned — needed when `--port 0` lets the OS pick a free ephemeral port (e.g. in tests).

A bind failure (port already in use) raises `OSError` right at server.py:52, before any client can connect — distinct from a `ConnectionError` during `recv`/`sendall` on an already-established connection.

## How an action message gets picked up

Concrete trace: alice's client sends `{"type": "action", "action": "call", "amount": null}` while it's her turn.

Reading it off the wire: alice's connection thread is looping on `conn.recv(4096)` inside `_handle_connection` (server.py:63-85).
When the bytes arrive, they're buffered and split on `\n`, then decoded (server.py:73) into the message dict.

Nothing in the message itself says "this is seat 0" — the server doesn't trust a client-supplied seat number.
Instead, server.py:77, `seat = self._seat_for_conn(conn)`, looks up which `Seat` has `seat.conn is conn` — i.e. which seat this specific TCP connection was bound to back when `_handle_join` ran.
That's how the server attributes the message to alice specifically.
It then pushes `(seat.index, message)` → `(0, {...})` onto `self.events` (server.py:79).

Picking it up: the main thread is parked inside `_pump_until_action_applied` (server.py:173-194) on `self.events.get(timeout=...)` (server.py:184), because it already determined `actingSeat = seats[table.toAct]` was seat 0 and was waiting specifically for that.
`events.get()` unblocks and returns the `(0, message)` tuple that was just enqueued.

That's handed to `_handle_event(0, message)` (server.py:196), which checks `msgType == 'action'` and — the actual gate tying the message to "alice's turn" — server.py:211, `if seatIndex != self.table.toAct:`.
Since `seatIndex` (0) matches `table.toAct` (0), the action is accepted and applied via `table.applyAction(0, 'call', None)`.
If bob's connection had sent an action instead, `_seat_for_conn` would resolve to seat 1, the tuple would be `(1, message)`, and this same check would reject it with "It is not your turn." (server.py:212-214) without touching table state.

So the "pickup" is really the queue acting as the handoff between per-connection reader threads and the single game-logic thread, with seat identity carried by connection object identity rather than by anything in the message payload.
