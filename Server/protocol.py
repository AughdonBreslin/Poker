import json
from typing import Optional


def encode(message: dict) -> bytes:
    return (json.dumps(message) + "\n").encode("utf-8")


def decode(line: bytes) -> dict:
    return json.loads(line.decode("utf-8"))


def join(username: str, token: Optional[str] = None) -> dict:
    return {"type": "join", "username": username, "token": token}


def welcome(seat: int, token: str, stack: int, sb: int, bb: int) -> dict:
    return {"type": "welcome", "seat": seat, "token": token, "stack": stack, "sb": sb, "bb": bb}


def state(street: str, board: list, pot: int, to_act: int, stacks: list,
          current_bet: int, call_amount: int, legal_actions: list,
          hole_cards: list = None, bets: list = None) -> dict:
    return {
        "type": "state", "street": street, "board": board, "pot": pot,
        "to_act": to_act, "stacks": stacks, "current_bet": current_bet,
        "call_amount": call_amount, "legal_actions": legal_actions,
        "hole_cards": hole_cards or [],
        "bets": bets or [0, 0],
    }


def hand_result(board: list, hole_cards: dict, winners: list, pot: int, stacks: list) -> dict:
    return {
        "type": "hand_result", "board": board, "hole_cards": hole_cards,
        "winners": winners, "pot": pot, "stacks": stacks,
    }


def error(message: str) -> dict:
    return {"type": "error", "message": message}


def action(action: str, amount: Optional[int] = None) -> dict:
    return {"type": "action", "action": action, "amount": amount}


def opponent_disconnected(timeout: int) -> dict:
    return {"type": "opponent_disconnected", "timeout": timeout}


def opponent_sitting_out(time_remaining: int, voluntary: bool) -> dict:
    return {"type": "opponent_sitting_out", "time_remaining": time_remaining, "voluntary": voluntary}


def opponent_left(reason: str) -> dict:
    return {"type": "opponent_left", "reason": reason}


def session_end(reason: str, final_stacks: list) -> dict:
    return {"type": "session_end", "reason": reason, "final_stacks": final_stacks}


def sit_out(when: str) -> dict:
    return {"type": "sit_out", "when": when}


def sit_in() -> dict:
    return {"type": "sit_in"}


def quit_message() -> dict:
    return {"type": "quit"}
