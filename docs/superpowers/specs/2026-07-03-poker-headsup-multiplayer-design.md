# Heads-Up Multiplayer Poker — Design Spec

## Purpose

Enable playing a real hand of No-Limit Hold'em, heads-up (1v1), across two
terminal instances connected to a local server.
This becomes the playground for testing the poker regret-minimization (CFR)
agent later — the wire protocol is deliberately bot-friendly from day one so
a future agent can connect as a client the same way a human terminal does.

This is separate from the existing equity simulator in `src/poker.py`, which
runs millions of Monte Carlo iterations with no betting at all.
That code path is untouched by this work.

## Non-goals

- More than two players / multiple tables.
- Side pots (not needed at two players — see Betting Rules below).
- Server-restart durability for in-progress hand state (accounts and hand
  history persist across restarts; a mid-hand crash loses that one hand).
- Authentication beyond a username (no passwords) — this is a personal tool
  for known players, not a public-facing service.

## Architecture

- `src/card.py`, `src/deck.py`, `src/hand.py`, `src/board.py`,
  `src/evaluator.py` — unchanged. Reused as-is.
- `src/player.py` — extended. In addition to existing `number`/`stackSize`:
  `hand: Hand`, `folded: bool`, `allIn: bool`, `betThisStreet: int`,
  `totalBetThisHand: int`.
- `src/table.py` — extended in place, not replaced.
  `Table.players: List[Player]` becomes the real source of truth — this
  fixes an existing mismatch where `Player.stackSize` was never actually
  used anywhere in the codebase.
  `Table.hands` becomes a read-only derived property (`[p.hand for p in
  self.players]`), and the constructor still accepts `hands=` and
  translates it into `Player` objects internally. This is required, not
  optional: `src/equity_calculator.py` has 30+ read-only references to
  `table.hands`, `src/simulator.py` duplicates `poker.py`'s usage, and
  `test/test_equity_calculator.py` constructs tables via `Table(hands=[...],
  board=...)`. The derived-property approach means none of those files
  change at all.
  New state: `pot`, `street`, `currentBet`, `toAct`, `lastRaiseSize`.
  New methods: `startNewHand()`, `applyAction(seat, action, amount=None)`,
  `isBettingRoundComplete()`, `advanceStreet()`, `isHandComplete()`,
  `resolveShowdown()`.
  Existing methods (`commenceRound`, `dealToHands`, `reset`, `moveButton`)
  are unchanged in behavior.
  `Table` is the session object — since `startNewHand()` only resets
  per-hand `Player` fields and never touches `stackSize`, no separate
  session-management class is needed.
  Betting-round rules (legal actions, min-raise) live as plain methods on
  `Table` rather than a separate `BettingRound` class — heads-up scope
  doesn't justify the extra abstraction; revisit if multi-way pots or
  multiple tables get added later.
- `src/poker.py` — no changes needed. `table.hands[i].hand` keeps working
  unmodified through the derived property. It never calls the new betting
  methods, so it never blocks on anything.
- `Server/protocol.py` (new) — shared JSON-lines message schema used by both
  server and client.
- `Server/server.py` — rewritten. Owns one `Table(numPlayers=2, ...)`,
  thread-per-connection, argparse for `--host --port --stack --sb --bb
  --sitout-duration`. Drives the loop: `startNewHand()` → broadcast state →
  block on the socket for whichever seat is `toAct` → `applyAction()` →
  repeat until hand/session over. Owns hand-history logging and the accounts
  store.
- `Server/client.py` — rewritten. Connects (sending a saved token if it has
  one), renders a plain-text table view from `state` messages, prompts only
  when `to_act == self.seat`, sends `action` messages. Persists its session
  token to a local file so relaunching the client can rejoin its seat.

**Why `Table` gains betting instead of a separate engine class:** pot,
turn order, and betting state are physical properties of a table, not of a
network connection. Keeping them on `Table` means a future CFR trainer can
drive hands directly in-process — no networking, no sockets — since
`Table.applyAction()` is a synchronous, non-blocking state mutation. The
*waiting* for a decision belongs entirely to the caller (the server blocks
on a socket; the simulator never calls these methods at all; a CFR trainer
would call `applyAction()` in a tight self-play loop).

## Protocol (JSON lines, one object per line over TCP)

**Client → server:**
- `join {username, token?}` — token omitted or unrecognized assigns the next
  open seat and generates a new token; a recognized token reclaims that seat
  regardless of its current connection state (subject to the state machine
  below).
- `action {action: fold|check|call|raise, amount?}` — amount required only
  for `raise`.
- `sit_out {when: immediately|next_hand|next_bb}`
- `sit_in`
- `quit`

**Server → client:**
- `welcome {seat, token, stack, sb, bb}`
- `state {street, board, pot, to_act, stacks, current_bet, call_amount,
  legal_actions}` — broadcast to both clients after every mutation.
- `hand_result {board, hole_cards, winner, pot, stacks}`
- `error {message}` — invalid action; re-prompts the same seat.
- `opponent_disconnected {timeout}`
- `opponent_sitting_out {time_remaining, voluntary}`
- `opponent_left {reason}`
- `session_end {reason, final_stacks}`

## Betting rules

- Heads-up turn order: button posts small blind and acts first preflop;
  non-button (big blind) acts first on every postflop street.
- Min-raise: a raise must be at least the size of the previous bet/raise on
  that street, except an all-in for less is always legal to make.
- **All-in legal actions:** once a player is all-in (stack reaches zero),
  the facing player's only legal actions are `fold` or `call` — never
  `raise`. There's no opponent stack left for a raise to be meaningful
  against, regardless of the facing player's own stack size.
- If a call is capped by one player's stack (they're all-in for less than
  what's been bet), the uncalled excess is returned to the other player's
  stack before showdown resolves. No side pots needed at two players.

## Connection state machine (per seat)

- **ACTIVE** — connected, playing normally.
- **DISCONNECTED_IN_HAND** — was active, connection dropped while holding a
  live hand. 30-second timer; the hand is frozen (not folded) during this
  window.
  - Reconnect within 30s → back to ACTIVE, hand resumes exactly where it
    left off.
  - Timeout → current hand auto-folds, seat moves to SITTING_OUT.
- **SITTING_OUT** — one state regardless of how it's entered (disconnect
  auto-fold, or an explicit `sit_out`). Seat is held, no new hands are dealt
  (with only two seats, this pauses the table entirely). A single timer of
  5-10 minutes applies in both cases — default 5 minutes, configurable via
  `--sitout-duration`.
  - Voluntary entry via `sit_out`, with three possible boundaries:
    `immediately` folds the current hand if one is in progress (same as the
    disconnect auto-fold, but without leaving the table) and transitions to
    SITTING_OUT right away; `next_hand` finishes the current hand normally,
    then transitions before the next hand is dealt; `next_bb` plays out the
    hand in which the player is next due to post the big blind, then
    transitions starting the following hand.
  - Reconnect/`sit_in` within the window → back to ACTIVE.
  - Timeout → fully removed (LEFT), triggers cash-out.
- **LEFT (immediate)** — triggered identically by an explicit `quit` or by a
  disconnect that happens while not actively holding a live hand (between
  hands, or already folded this hand) — both are treated as the same case.
  Auto-folds the current hand if one is in progress and not yet folded,
  then immediate full removal. No grace period.
- **LEFT** — terminal state, reached via SITTING_OUT timeout or LEFT
  (immediate). Triggers cash-out.

## Accounts and persistence

- Server-side store: `accounts.json`, mapping `username → balance`. A plain
  file is sufficient at two concurrent writers; revisit with SQLite only if
  this grows beyond a personal two-seat table.
- `join` carries a `username`. The server looks up or creates the account.
- **Buy-in:** on join, the requested buy-in is deducted from the account
  balance into the table stack for that session. Balances can go negative
  for now — no cap tied to the account balance.
- **Cash-out:** on reaching LEFT (quit, sitout timeout, or session-ending
  bust), the current table stack is credited back to the account balance
  and the table stack is zeroed.
- Persisted to disk at every buy-in/cash-out, and after every completed
  hand as a safety net — a server crash loses at most the in-progress hand,
  never the session's chip movements.
- **Hand history log:** `logs/hands/<session-start-timestamp>.jsonl` on the
  server, one JSON record per completed hand (hole cards, board, actions,
  pot, winner, stacks before/after). Written alongside the accounts
  persistence, at the same point after each hand completes.

## Testing

- `Table`'s new betting methods are unit-testable with zero networking,
  following the existing `test/test_*.py` pattern: betting-round
  progression, pot math, all-in/uncalled-bet handling, turn order, and win
  determination via the existing `Evaluator`.
- The socket layer gets a local integration test that spins up the server
  and two client sockets in-process, covering a full hand end-to-end and
  the reconnect/sit-out state transitions.
