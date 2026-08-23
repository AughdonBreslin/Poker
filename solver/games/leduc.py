"""Leduc hold'em: the second extensive-form game used to verify solver/cfr/,
adding a betting round and a public card so the information-set
representation has to generalize past Kuhn's private-card-plus-history.

Literature-standard variant, so results stay comparable to published Leduc
numbers: a 6-card deck of two suits over three ranks (J < Q < K), each
player antes 1 and is dealt one private card, a betting round, one public
card, a second betting round. Fixed bet size 2 in round one and 4 in round
two, with a cap of two raises per round (a bet and one raise). At showdown a
private card matching the public card's rank beats any unpaired holding,
otherwise the higher private rank wins; equal ranks split, which is a real
outcome here rather than a rounding artifact, since each rank appears twice.

History is a string of 'f' (fold), 'c' (check or call) and 'r' (bet or
raise). A '/' may appear where the public card is revealed, but it is a
display convention rather than data: the tree walk builds histories by
appending a single action character, so 'cccc' and 'cc/cc' are the same
history and parse identically. Round boundaries are recovered from the
action sequence, which is unambiguous, and info_set() renders the '/' back.
"""

import itertools

RANKS = ("J", "Q", "K")
DECK = ("J", "J", "Q", "Q", "K", "K")
ACTIONS = ("f", "c", "r")
ANTE = 1
BET_SIZES = (2, 4)

# A betting round ends when both players check, when a call closes a bet, or
# when a player folds. Folds are handled separately, since they end the hand
# rather than the round.
_ROUND_CLOSING = frozenset({"cc", "crc", "crrc", "rc", "rrc"})


def _legal_in_round(round_history):
    raises = round_history.count("r")
    if raises == 0:
        return ("c", "r")
    if raises < 2:
        return ACTIONS
    return ("f", "c")


def _parse(history):
    """Walk a history and return (round_index, round_history, folded, contributions).

    `folded` is the player who folded, or None. A completed hand is reported
    as round_index 2. `contributions` is what each player has put in the pot,
    starting at the ante. Raises ValueError on a history that could not have
    been reached by legal play.
    """
    round_index = 0
    round_history = ""
    folded = None
    contributions = [ANTE, ANTE]

    for action in history:
        if action == "/":
            continue
        if folded is not None or round_index > 1:
            raise ValueError(f"action {action!r} follows the end of the hand in {history!r}")
        if action not in _legal_in_round(round_history):
            raise ValueError(f"action {action!r} is not legal in {history!r}")

        player = len(round_history) % 2
        if action == "f":
            folded = player
            round_history += action
            continue
        if action == "c":
            contributions[player] = contributions[1 - player]
        else:
            contributions[player] = contributions[1 - player] + BET_SIZES[round_index]

        round_history += action
        if round_history in _ROUND_CLOSING:
            round_index += 1
            round_history = ""

    return round_index, round_history, folded, contributions


def deal(rng):
    return tuple(rng.sample(DECK, 3))


def deals():
    """Every equally likely deal, for computations that must be exact.

    The deck holds two cards of each rank, so the 120 permutations include
    deals where two of the three cards share a rank.
    """
    return itertools.permutations(DECK, 3)


def current_player(history):
    _, round_history, _, _ = _parse(history)
    return len(round_history) % 2


def is_terminal(history):
    round_index, _, folded, _ = _parse(history)
    return folded is not None or round_index > 1


def contributions(history):
    """What each player has put in the pot at `history`, ante included."""
    _, _, _, put_in = _parse(history)
    return tuple(put_in)


def bet_size(history):
    """What a bet or raise costs in the round `history` is currently in."""
    round_index, _, folded, _ = _parse(history)
    if folded is not None or round_index > 1:
        raise ValueError(f"bet_size called on terminal history {history!r}")
    return BET_SIZES[round_index]


def legal_actions(history):
    round_index, round_history, folded, _ = _parse(history)
    if folded is not None or round_index > 1:
        raise ValueError(f"legal_actions called on terminal history {history!r}")
    return _legal_in_round(round_history)


def _showdown(cards):
    """Utility sign to player 0 at showdown: 1, -1, or 0 on a split."""
    private_zero, private_one, public = cards
    if private_zero == public and private_one != public:
        return 1
    if private_one == public and private_zero != public:
        return -1
    return (RANKS.index(private_zero) > RANKS.index(private_one)) - (
        RANKS.index(private_zero) < RANKS.index(private_one)
    )


def payoff(cards, history):
    round_index, _, folded, contributions = _parse(history)

    if folded is not None:
        forfeited = contributions[folded]
        return -forfeited if folded == 0 else forfeited

    if round_index <= 1:
        raise ValueError(f"payoff called on non-terminal history {history!r}")

    # A betting round can only close with matched bets, so at showdown both
    # players have contributed the same amount and the winner gains exactly
    # what the loser put in.
    return _showdown(cards) * contributions[0]


def render_history(history):
    """Render a validated history with '/' where the public card is revealed."""
    actions = history.replace("/", "")
    round_history = ""
    for i, action in enumerate(actions):
        round_history += action
        if round_history in _ROUND_CLOSING:
            return actions[: i + 1] + "/" + actions[i + 1 :]
    return actions


def info_set(cards, history):
    round_index, round_history, folded, _ = _parse(history)
    if folded is not None or round_index > 1:
        raise ValueError(f"info_set called on terminal history {history!r}")

    player = len(round_history) % 2
    visible = cards[player] if round_index == 0 else cards[player] + cards[2]
    return visible + render_history(history)
