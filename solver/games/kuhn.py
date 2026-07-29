"""Kuhn poker: the extensive-form game used to verify solver/cfr/ against a
hand-checkable closed-form equilibrium before scaling up to Leduc.

Each player antes 1 and is dealt one card from a 3-card deck (J < Q < K).
History is a string of 'p' (pass: check or fold) and 'b' (bet or call).
"""

CARDS = ("J", "Q", "K")
ACTIONS = ("p", "b")

TERMINAL_HISTORIES = {"pp", "pbp", "pbb", "bp", "bb"}


def current_player(history):
    return len(history) % 2


def is_terminal(history):
    return history in TERMINAL_HISTORIES


def legal_actions(history):
    return ACTIONS


def payoff(cards, history):
    higher = 1 if CARDS.index(cards[0]) > CARDS.index(cards[1]) else -1

    if history == "pp":
        return higher
    if history == "pbp":
        return -1
    if history == "pbb":
        return 2 * higher
    if history == "bp":
        return 1
    if history == "bb":
        return 2 * higher

    raise ValueError(f"payoff called on non-terminal history {history!r}")


def deal(rng):
    return tuple(rng.sample(CARDS, 2))
