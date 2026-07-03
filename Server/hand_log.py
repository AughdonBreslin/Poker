import json
import os
from threading import Lock


class HandLogger:
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self._lock = Lock()

    def log_hand(self, record: dict):
        with self._lock:
            with open(self.path, "a") as f:
                f.write(json.dumps(record) + "\n")
