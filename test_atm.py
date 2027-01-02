"""Tests for the ATM simulator."""

import json
import os
import tempfile
import unittest

from atm import ATM


class TestATM(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.tmp.close()
        os.unlink(self.tmp.name)
        self.atm = ATM(balance_file=self.tmp.name)

    def tearDown(self):
        if os.path.exists(self.tmp.name):
            os.unlink(self.tmp.name)

    def test_authenticate_correct_pin(self):
        self.assertTrue(self.atm.authenticate("1234"))

    def test_authenticate_wrong_pin(self):
        self.assertFalse(self.atm.authenticate("0000"))

    def test_invalid_starting_pin_fails(self):
        for bad_pin in ("abc", "123", "12345", 1234, None):
            with self.assertRaises(ValueError):
                ATM(pin=bad_pin, balance_file=self.tmp.name)

    def test_invalid_max_attempts_fails(self):
        for bad_limit in (0, -1):
            with self.assertRaises(ValueError):
                ATM(balance_file=self.tmp.name, max_attempts=bad_limit)
        for bad_limit in ("3", 2.5, True, None):
            with self.assertRaises(TypeError):
                ATM(balance_file=self.tmp.name, max_attempts=bad_limit)

    def test_deposit_increases_balance(self):
        self.assertEqual(self.atm.deposit(500), 500)
        self.assertEqual(self.atm.check_balance(), 500)

    def test_withdraw_decreases_balance(self):
        self.atm.deposit(500)
        self.assertEqual(self.atm.withdraw(200), 300)

    def test_withdraw_more_than_balance_fails(self):
        self.atm.deposit(100)
        with self.assertRaises(ValueError):
            self.atm.withdraw(200)

    def test_deposit_negative_fails(self):
        with self.assertRaises(ValueError):
            self.atm.deposit(-50)

    def test_deposit_non_numeric_fails(self):
        with self.assertRaises(TypeError):
            self.atm.deposit("100")

    def test_deposit_nan_fails(self):
        with self.assertRaises(ValueError):
            self.atm.deposit(float("nan"))
        self.assertEqual(self.atm.check_balance(), 0)

    def test_deposit_inf_fails(self):
        with self.assertRaises(ValueError):
            self.atm.deposit(float("inf"))
        self.assertEqual(self.atm.check_balance(), 0)

    def test_withdraw_nan_fails(self):
        self.atm.deposit(500)
        with self.assertRaises(ValueError):
            self.atm.withdraw(float("nan"))
        self.assertEqual(self.atm.check_balance(), 500)

    def test_withdraw_inf_fails(self):
        self.atm.deposit(500)
        with self.assertRaises(ValueError):
            self.atm.withdraw(float("inf"))
        self.assertEqual(self.atm.check_balance(), 500)

    def test_three_small_deposits_equal_0_3(self):
        self.assertEqual(self.atm.deposit(0.1), 0.1)
        self.assertEqual(self.atm.deposit(0.1), 0.2)
        self.assertEqual(self.atm.deposit(0.1), 0.3)
        self.assertEqual(self.atm.check_balance(), 0.3)

    def test_withdraw_small_amounts_leave_exact_balance(self):
        self.atm.deposit(1)
        self.assertEqual(self.atm.withdraw(0.1), 0.9)
        self.assertEqual(self.atm.withdraw(0.1), 0.8)
        self.assertEqual(self.atm.withdraw(0.1), 0.7)

    def test_deposit_rounds_amount_to_two_decimals(self):
        self.assertEqual(self.atm.deposit(0.126), 0.13)
        self.assertEqual(self.atm.check_balance(), 0.13)

    def test_withdraw_rounds_amount_to_two_decimals(self):
        self.atm.deposit(10)
        self.assertEqual(self.atm.withdraw(0.126), 9.87)
        self.assertEqual(self.atm.check_balance(), 9.87)

    def test_history_records_transactions(self):
        self.atm.deposit(500)
        self.atm.withdraw(200)
        history = self.atm.get_history()
        self.assertEqual(len(history), 2)
        self.assertIn("Deposited 500", history[0])
        self.assertIn("Withdrew 200", history[1])

    def test_balance_persists_to_file(self):
        self.atm.deposit(700)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 700)

    def test_history_persists_to_file(self):
        self.atm.deposit(500)
        self.atm.withdraw(200)
        fresh = ATM(balance_file=self.tmp.name)
        history = fresh.get_history()
        self.assertEqual(len(history), 2)
        self.assertIn("Deposited 500", history[0])
        self.assertIn("Withdrew 200", history[1])

    def test_old_balance_file_without_history_loads(self):
        with open(self.tmp.name, "w") as f:
            json.dump({"balance": 250}, f)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 250)
        self.assertEqual(fresh.get_history(), [])

    def test_three_wrong_pins_lock_account(self):
        self.assertFalse(self.atm.authenticate("0000"))
        self.assertFalse(self.atm.authenticate("1111"))
        self.assertFalse(self.atm.authenticate("2222"))
        self.assertTrue(self.atm.locked)

    def test_correct_pin_after_lockout_still_denied(self):
        for _ in range(3):
            self.atm.authenticate("0000")
        self.assertFalse(self.atm.authenticate("1234"))

    def test_successful_auth_resets_failed_attempts(self):
        self.atm.authenticate("0000")
        self.atm.authenticate("0000")
        self.assertTrue(self.atm.authenticate("1234"))
        self.assertFalse(self.atm.locked)
        self.atm.authenticate("0000")
        self.atm.authenticate("0000")
        self.assertFalse(self.atm.locked)

    def test_change_pin_with_correct_old_pin(self):
        self.assertTrue(self.atm.change_pin("1234", "5678"))
        self.assertTrue(self.atm.authenticate("5678"))
        self.assertFalse(self.atm.authenticate("1234"))

    def test_change_pin_wrong_old_pin_fails(self):
        with self.assertRaises(ValueError):
            self.atm.change_pin("0000", "5678")
        self.assertTrue(self.atm.authenticate("1234"))

    def test_change_pin_invalid_new_pin_fails(self):
        for bad in ("123", "12345", "12a4", ""):
            with self.assertRaises(ValueError):
                self.atm.change_pin("1234", bad)
        self.assertTrue(self.atm.authenticate("1234"))

    def test_change_pin_non_ascii_digits_fails(self):
        with self.assertRaises(ValueError):
            self.atm.change_pin("1234", "²³⁴⁵")
        self.assertTrue(self.atm.authenticate("1234"))

    def test_changed_pin_persists_to_file(self):
        self.atm.change_pin("1234", "9876")
        fresh = ATM(balance_file=self.tmp.name)
        self.assertTrue(fresh.authenticate("9876"))
        self.assertFalse(fresh.authenticate("1234"))

    def test_wrong_old_pin_in_change_pin_counts_toward_lockout(self):
        for _ in range(3):
            with self.assertRaises(ValueError):
                self.atm.change_pin("9999", "5678")
        self.assertTrue(self.atm.locked)
        self.assertFalse(self.atm.authenticate("1234"))

    def test_successful_change_pin_resets_failed_attempts(self):
        self.assertFalse(self.atm.authenticate("0000"))
        self.assertFalse(self.atm.authenticate("0000"))
        self.assertTrue(self.atm.change_pin("1234", "5678"))
        self.assertFalse(self.atm.authenticate("0000"))
        self.assertFalse(self.atm.authenticate("0000"))
        self.assertFalse(self.atm.locked)
        self.assertTrue(self.atm.authenticate("5678"))

    def test_change_pin_when_locked_fails(self):
        for _ in range(3):
            self.atm.authenticate("0000")
        with self.assertRaises(ValueError):
            self.atm.change_pin("1234", "5678")

    def test_corrupt_balance_file_starts_fresh(self):
        with open(self.tmp.name, "w") as f:
            f.write("{not valid json")
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 0)
        self.assertEqual(fresh.get_history(), [])

    def test_empty_balance_file_starts_fresh(self):
        with open(self.tmp.name, "w") as f:
            f.write("")
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 0)

    def test_non_object_balance_file_starts_fresh(self):
        with open(self.tmp.name, "w") as f:
            f.write("[1, 2, 3]")
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 0)

    def test_deposit_after_corrupt_file_rewrites_valid_file(self):
        with open(self.tmp.name, "w") as f:
            f.write("corrupt")
        fresh = ATM(balance_file=self.tmp.name)
        fresh.deposit(100)
        reloaded = ATM(balance_file=self.tmp.name)
        self.assertEqual(reloaded.check_balance(), 100)
    def test_string_balance_in_file_starts_at_zero(self):
        with open(self.tmp.name, "w") as f:
            json.dump({"balance": "not-a-number", "history": [], "pin": "1234"}, f)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 0)
        self.assertEqual(fresh.deposit(100), 100)

    def test_negative_balance_in_file_starts_at_zero(self):
        with open(self.tmp.name, "w") as f:
            json.dump({"balance": -500, "history": [], "pin": "1234"}, f)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 0)
        fresh.deposit(50)
        self.assertEqual(fresh.withdraw(10), 40)

    def test_non_finite_balance_in_file_starts_at_zero(self):
        with open(self.tmp.name, "w") as f:
            f.write('{"balance": NaN, "history": [], "pin": "1234"}')
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 0)

    def test_boolean_balance_in_file_starts_at_zero(self):
        with open(self.tmp.name, "w") as f:
            json.dump({"balance": True, "history": [], "pin": "1234"}, f)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 0)


    def test_non_string_history_entries_are_ignored(self):
        with open(self.tmp.name, "w") as f:
            json.dump({"balance": 50, "history": [123, "Deposited 10", None, ["x"]], "pin": "1234"}, f)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.get_history(), ["Deposited 10"])
        self.assertEqual(fresh.check_balance(), 50)
    
    
    def test_failed_save_leaves_old_balance_file_intact(self):
        self.atm.deposit(250)
        with open(self.tmp.name) as f:
            before = f.read()
        original_dump = json.dump
        def crashing_dump(*args, **kwargs):
            raise OSError("simulated disk failure")
        json.dump = crashing_dump
        try:
            with self.assertRaises(OSError):
                self.atm.deposit(10)
        finally:
            json.dump = original_dump
        with open(self.tmp.name) as f:
            self.assertEqual(f.read(), before)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 250)
    def test_save_leaves_no_temp_files(self):
        self.atm.deposit(100)
        directory = os.path.dirname(self.tmp.name)
        leftovers = [name for name in os.listdir(directory) if name.startswith(".balance-")]
        self.assertEqual(leftovers, [])

    def test_deposit_that_would_overflow_balance_is_rejected(self):
        self.atm.deposit(1e308)
        with self.assertRaises(ValueError):
            self.atm.deposit(1e308)
        self.assertEqual(self.atm.check_balance(), 1e308)
        self.assertEqual(self.atm.get_history(), ["Deposited 1e+308"])

    def test_rejected_overflow_deposit_keeps_saved_balance(self):
        self.atm.deposit(1e308)
        with self.assertRaises(ValueError):
            self.atm.deposit(1e308)
        fresh = ATM(balance_file=self.tmp.name)
        self.assertEqual(fresh.check_balance(), 1e308)

    def test_failed_save_rolls_back_deposit_and_withdrawal(self):
        self.atm.deposit(250)
        original_dump = json.dump
        def crashing_dump(*args, **kwargs):
            raise OSError("simulated disk failure")
        json.dump = crashing_dump
        try:
            with self.assertRaises(OSError):
                self.atm.deposit(10)
            with self.assertRaises(OSError):
                self.atm.withdraw(10)
        finally:
            json.dump = original_dump
        self.assertEqual(self.atm.check_balance(), 250)
        self.assertEqual(self.atm.get_history(), ["Deposited 250"])

    def test_failed_save_rolls_back_pin_change(self):
        original_dump = json.dump
        def crashing_dump(*args, **kwargs):
            raise OSError("simulated disk failure")
        json.dump = crashing_dump
        try:
            with self.assertRaises(OSError):
                self.atm.change_pin("1234", "9999")
        finally:
            json.dump = original_dump
        self.assertTrue(self.atm.authenticate("1234"))
        self.assertFalse(self.atm.authenticate("9999"))

    def test_invalid_balance_file_type_fails(self):
        for bad_path in (None, 123, ["balance.json"]):
            with self.assertRaises(TypeError):
                ATM(balance_file=bad_path)

    def test_empty_balance_file_path_fails(self):
        with self.assertRaises(ValueError):
            ATM(balance_file="")

    def test_change_pin_to_same_pin_is_rejected(self):
        with self.assertRaises(ValueError):
            self.atm.change_pin("1234", "1234")
        self.assertTrue(self.atm.authenticate("1234"))

    def test_rejected_same_pin_change_does_not_count_toward_lockout(self):
        self.assertFalse(self.atm.authenticate("0000"))
        self.assertFalse(self.atm.authenticate("0000"))
        with self.assertRaises(ValueError):
            self.atm.change_pin("1234", "1234")
        self.assertFalse(self.atm.locked)
        self.assertTrue(self.atm.authenticate("1234"))

    def test_remaining_attempts_counts_down_and_resets(self):
        self.assertEqual(self.atm.remaining_attempts, 3)
        self.assertFalse(self.atm.authenticate("0000"))
        self.assertEqual(self.atm.remaining_attempts, 2)
        self.assertTrue(self.atm.authenticate("1234"))
        self.assertEqual(self.atm.remaining_attempts, 3)

    def test_remaining_attempts_never_goes_below_zero_when_locked(self):
        for _ in range(5):
            self.assertFalse(self.atm.authenticate("0000"))
        self.assertTrue(self.atm.locked)
        self.assertEqual(self.atm.remaining_attempts, 0)

    def test_mini_statement_returns_most_recent_transactions(self):
        self.atm.deposit(100)
        self.atm.deposit(50)
        self.atm.withdraw(20)
        self.assertEqual(self.atm.mini_statement(2), ["Deposited 50", "Withdrew 20"])
        self.assertEqual(len(self.atm.mini_statement()), 3)

    def test_mini_statement_rejects_bad_limit(self):
        with self.assertRaises(ValueError):
            self.atm.mini_statement(0)
        with self.assertRaises(TypeError):
            self.atm.mini_statement("5")
        with self.assertRaises(TypeError):
            self.atm.mini_statement(True)

    def test_transaction_totals_sums_deposits_and_withdrawals(self):
        self.assertEqual(self.atm.transaction_totals(), {"deposited": 0.0, "withdrew": 0.0})
        self.atm.deposit(100.10)
        self.atm.deposit(50.20)
        self.atm.withdraw(20.05)
        self.assertEqual(self.atm.transaction_totals(), {"deposited": 150.3, "withdrew": 20.05})

    def test_transaction_totals_ignores_malformed_history_entries(self):
        self.atm.deposit(100)
        self.atm.history.extend(["Deposited lots", "Withdrew -5", "Deposited inf", "Note 10", "Deposited"])
        self.assertEqual(self.atm.transaction_totals(), {"deposited": 100.0, "withdrew": 0.0})

    def test_largest_transaction_returns_biggest_entry(self):
        self.assertIsNone(self.atm.largest_transaction())
        self.atm.deposit(100)
        self.atm.deposit(250.50)
        self.atm.withdraw(80)
        self.assertEqual(self.atm.largest_transaction(), {"type": "Deposited", "amount": 250.5})

    def test_largest_transaction_ignores_malformed_history_entries(self):
        self.atm.history.extend(["Deposited lots", "Withdrew -500", "Deposited inf", "Note 999"])
        self.assertIsNone(self.atm.largest_transaction())
        self.atm.deposit(40)
        self.atm.history.append("Withdrew nan")
        self.assertEqual(self.atm.largest_transaction(), {"type": "Deposited", "amount": 40.0})

    def test_average_transaction_returns_mean_amount(self):
        self.assertIsNone(self.atm.average_transaction())
        self.atm.deposit(100)
        self.atm.deposit(50)
        self.atm.withdraw(30)
        self.assertEqual(self.atm.average_transaction(), 60.0)

    def test_average_transaction_ignores_malformed_history_entries(self):
        self.atm.history.extend(["Deposited lots", "Withdrew -500", "Deposited inf", "Note 999"])
        self.assertIsNone(self.atm.average_transaction())
        self.atm.deposit(40)
        self.atm.history.append("Withdrew nan")
        self.assertEqual(self.atm.average_transaction(), 40.0)

    def test_smallest_transaction_returns_smallest_entry(self):
        self.assertIsNone(self.atm.smallest_transaction())
        self.atm.deposit(100)
        self.atm.deposit(250.50)
        self.atm.withdraw(30.25)
        self.assertEqual(self.atm.smallest_transaction(), {"type": "Withdrew", "amount": 30.25})

    def test_smallest_transaction_ignores_malformed_history_entries(self):
        self.atm.history.extend(["Deposited lots", "Withdrew -1", "Deposited inf", "Note 1"])
        self.assertIsNone(self.atm.smallest_transaction())
        self.atm.deposit(40)
        self.atm.history.append("Withdrew nan")
        self.assertEqual(self.atm.smallest_transaction(), {"type": "Deposited", "amount": 40.0})

    def test_history_by_type_returns_only_that_type(self):
        self.atm.deposit(100)
        self.atm.withdraw(30.25)
        self.atm.deposit(50)
        self.atm.history.extend(["Deposited lots", "Withdrew -5", "Deposited inf"])
        self.assertEqual(self.atm.history_by_type("Deposited"), ["Deposited 100", "Deposited 50"])
        self.assertEqual(self.atm.history_by_type("Withdrew"), ["Withdrew 30.25"])

    def test_history_by_type_rejects_unknown_type(self):
        for kind in ("deposited", "Deposit", "", None):
            with self.assertRaises(ValueError):
                self.atm.history_by_type(kind)

    def test_transaction_count_counts_valid_entries_by_type(self):
        self.assertEqual(self.atm.transaction_count(), 0)
        self.atm.deposit(100)
        self.atm.deposit(50)
        self.atm.withdraw(30.25)
        self.assertEqual(self.atm.transaction_count(), 3)
        self.assertEqual(self.atm.transaction_count("Deposited"), 2)
        self.assertEqual(self.atm.transaction_count("Withdrew"), 1)

    def test_transaction_count_ignores_malformed_and_rejects_unknown_type(self):
        self.atm.deposit(100)
        self.atm.history.extend(["Deposited lots", "Withdrew -5", "Deposited inf", "Note 10"])
        self.assertEqual(self.atm.transaction_count(), 1)
        for kind in ("deposited", "Deposit", "", 123):
            with self.assertRaises(ValueError):
                self.atm.transaction_count(kind)

    def test_net_flow_is_deposits_minus_withdrawals(self):
        self.assertEqual(self.atm.net_flow(), 0.0)
        self.atm.deposit(100)
        self.atm.deposit(50.50)
        self.atm.withdraw(30.25)
        self.assertEqual(self.atm.net_flow(), 120.25)

    def test_net_flow_ignores_malformed_history_entries(self):
        self.atm.deposit(40)
        self.atm.history.extend(["Deposited lots", "Withdrew -5", "Deposited inf", "Note 10"])
        self.assertEqual(self.atm.net_flow(), 40.0)



    def test_has_sufficient_balance_true(self):
        self.atm.deposit(500)
        self.assertTrue(self.atm.has_sufficient_balance(500))
        self.assertTrue(self.atm.has_sufficient_balance(1))

    def test_has_sufficient_balance_false(self):
        self.atm.deposit(100)
        self.assertFalse(self.atm.has_sufficient_balance(101))
        self.assertFalse(self.atm.has_sufficient_balance(0))
        self.assertFalse(self.atm.has_sufficient_balance(-5))
        self.assertFalse(self.atm.has_sufficient_balance("50"))
        self.assertFalse(self.atm.has_sufficient_balance(True))



    def test_last_transaction_none_when_empty(self):
        self.assertIsNone(self.atm.last_transaction())
        self.atm.history.append("garbage entry here")
        self.assertIsNone(self.atm.last_transaction())

    def test_last_transaction_returns_latest_valid(self):
        self.atm.deposit(500)
        self.atm.withdraw(200)
        self.assertEqual(self.atm.last_transaction(), "Withdrew 200")
        self.atm.history.append("Deposited notanumber")
        self.assertEqual(self.atm.last_transaction(), "Withdrew 200")



    def test_history_summary_empty(self):
        summary = self.atm.history_summary()
        self.assertEqual(summary["count"], 0)
        self.assertEqual(summary["net_flow"], 0.0)
        self.assertIsNone(summary["largest"])
        self.assertIsNone(summary["last"])

    def test_history_summary_combines_history_stats(self):
        self.atm.deposit(100)
        self.atm.withdraw(30)
        summary = self.atm.history_summary()
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["deposited"], 100.0)
        self.assertEqual(summary["withdrew"], 30.0)
        self.assertEqual(summary["net_flow"], 70.0)
        self.assertEqual(summary["average"], 65.0)
        self.assertEqual(summary["last"], "Withdrew 30")

    def test_median_transaction_odd_and_even_counts(self):
        self.assertIsNone(self.atm.median_transaction())
        self.atm.deposit(100)
        self.atm.withdraw(30)
        self.atm.deposit(50)
        self.assertEqual(self.atm.median_transaction(), 50.0)
        self.atm.withdraw(10)
        self.assertEqual(self.atm.median_transaction(), 40.0)

    def test_median_transaction_ignores_malformed_history_entries(self):
        self.atm.deposit(40)
        self.atm.history.extend(["Deposited lots", "Withdrew -5", "Deposited inf", "Note 10"])
        self.assertEqual(self.atm.median_transaction(), 40.0)


    def test_transactions_at_least_filters_by_amount(self):
        self.atm.deposit(100)
        self.atm.withdraw(30)
        self.atm.deposit(50)
        self.assertEqual(self.atm.transactions_at_least(50), ["Deposited 100", "Deposited 50"])
        self.assertEqual(self.atm.transactions_at_least(101), [])

    def test_transactions_at_least_rejects_bad_minimum_and_ignores_malformed(self):
        self.atm.deposit(40)
        self.atm.history.extend(["Deposited lots", "Deposited inf", "Note 999"])
        self.assertEqual(self.atm.transactions_at_least(10), ["Deposited 40"])
        with self.assertRaises(TypeError):
            self.atm.transactions_at_least("10")
        with self.assertRaises(ValueError):
            self.atm.transactions_at_least(0)
        with self.assertRaises(ValueError):
            self.atm.transactions_at_least(float("inf"))

    def test_first_transaction_none_when_empty_or_only_malformed(self):
        self.assertIsNone(self.atm.first_transaction())
        self.atm.history.extend(["garbage entry here", "Deposited lots", "Withdrew -5"])
        self.assertIsNone(self.atm.first_transaction())

    def test_first_transaction_returns_oldest_valid(self):
        self.atm.history.append("Note 999")
        self.atm.deposit(500)
        self.atm.withdraw(200)
        self.assertEqual(self.atm.first_transaction(), "Deposited 500")


    def test_transactions_at_most_filters_by_amount(self):
        self.atm.deposit(100)
        self.atm.withdraw(30)
        self.atm.deposit(50)
        self.assertEqual(self.atm.transactions_at_most(50), ["Withdrew 30", "Deposited 50"])
        self.assertEqual(self.atm.transactions_at_most(29), [])

    def test_transactions_at_most_rejects_bad_maximum_and_ignores_malformed(self):
        self.atm.deposit(40)
        self.atm.history.extend(["Deposited lots", "Deposited inf", "Note 5", "Withdrew -5"])
        self.assertEqual(self.atm.transactions_at_most(100), ["Deposited 40"])
        with self.assertRaises(TypeError):
            self.atm.transactions_at_most("100")
        with self.assertRaises(TypeError):
            self.atm.transactions_at_most(True)
        with self.assertRaises(ValueError):
            self.atm.transactions_at_most(0)
        with self.assertRaises(ValueError):
            self.atm.transactions_at_most(float("inf"))


if __name__ == "__main__":
    unittest.main()
