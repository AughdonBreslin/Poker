import json
import os
import tempfile

from hand_log import HandLogger


class TestHandLogger:
    def test_log_hand_appends_one_json_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "hands", "session.jsonl")
            logger = HandLogger(path)
            logger.log_hand({"hand_number": 1, "pot": 200})
            logger.log_hand({"hand_number": 2, "pot": 350})

            with open(path) as f:
                lines = f.readlines()
            assert len(lines) == 2
            assert json.loads(lines[0]) == {"hand_number": 1, "pot": 200}
            assert json.loads(lines[1]) == {"hand_number": 2, "pot": 350}

    def test_log_hand_creates_parent_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nested", "dir", "session.jsonl")
            logger = HandLogger(path)
            logger.log_hand({"hand_number": 1})
            assert os.path.exists(path)
