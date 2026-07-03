import os
import tempfile

from accounts import AccountStore


class TestAccountStore:
    def test_new_account_has_zero_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            assert store.balance("audie") == 0

    def test_buy_in_deducts_from_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            new_balance = store.buy_in("audie", 1000)
            assert new_balance == -1000
            assert store.balance("audie") == -1000

    def test_buy_in_can_go_negative(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            store.buy_in("audie", 500)
            new_balance = store.buy_in("audie", 1000)
            assert new_balance == -1500

    def test_cash_out_credits_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            store.buy_in("audie", 1000)
            new_balance = store.cash_out("audie", 1300)
            assert new_balance == 300

    def test_balances_persist_across_store_instances(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "accounts.json")
            store1 = AccountStore(path)
            store1.buy_in("audie", 1000)
            store2 = AccountStore(path)
            assert store2.balance("audie") == -1000

    def test_accounts_are_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AccountStore(os.path.join(tmp, "accounts.json"))
            store.buy_in("audie", 1000)
            assert store.balance("opponent") == 0
