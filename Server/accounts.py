import json
import os
from threading import Lock


class AccountStore:
    def __init__(self, path: str):
        self.path = path
        self._lock = Lock()
        if os.path.exists(path):
            with open(path) as f:
                self._balances: dict = json.load(f)
        else:
            self._balances = {}

    def _save(self):
        tmp_path = self.path + ".tmp"
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(tmp_path, "w") as f:
            json.dump(self._balances, f)
        os.replace(tmp_path, self.path)

    def balance(self, username: str) -> int:
        with self._lock:
            return self._balances.get(username, 0)

    def buy_in(self, username: str, amount: int) -> int:
        with self._lock:
            self._balances[username] = self._balances.get(username, 0) - amount
            self._save()
            return self._balances[username]

    def cash_out(self, username: str, amount: int) -> int:
        with self._lock:
            self._balances[username] = self._balances.get(username, 0) + amount
            self._save()
            return self._balances[username]
