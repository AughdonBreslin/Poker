"""Kuhn poker: the extensive-form game used to verify solver/cfr/ against a
hand-checkable closed-form equilibrium before scaling up to Leduc.

Each player antes 1 and is dealt one card from a 3-card deck (J < Q < K).
History is a string of 'p' (pass: check or fold) and 'b' (bet or call).
"""

import itertools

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


def info_set(cards, history):
    return cards[current_player(history)] + history


def deals():
    """Every equally likely deal, for computations that must be exact."""
    return itertools.permutations(CARDS, 2)


# Kuhn's 1950 closed-form Nash equilibrium: a one-parameter family for the
# first-to-act player (alpha in [0, 1/3], the probability of bluff-betting a
# Jack), with a unique strategy for the second-to-act player. Formula
# confirmed via Wikipedia's Kuhn poker article, since Kuhn 1950 itself has no
# located free full text (research/papers.md). alpha = 1/6 is chosen here as
# a representative interior point rather than a boundary (alpha = 0 would
# never bet a King either, since 3*alpha = 0 too). Independently verified
# below (not just cited): test/test_kuhn.py checks this strategy has zero
# exploitability and a game value of exactly -1/18 to the first-to-act
# player, using solver/cfr/exploitability.py rather than trusting the
# formula alone.
_ALPHA = 1 / 6
EQUILIBRIUM_STRATEGY = {
    "J": [1 - _ALPHA, _ALPHA],
    "Q": [1.0, 0.0],
    "K": [1 - 3 * _ALPHA, 3 * _ALPHA],
    "Jp": [2 / 3, 1 / 3],
    "Qp": [1.0, 0.0],
    "Kp": [0.0, 1.0],
    "Jb": [1.0, 0.0],
    "Qb": [2 / 3, 1 / 3],
    "Kb": [0.0, 1.0],
    "Jpb": [1.0, 0.0],
    "Qpb": [0.5, 0.5],
    "Kpb": [0.0, 1.0],
}
