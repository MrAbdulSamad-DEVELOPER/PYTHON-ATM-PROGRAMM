"""Simple ATM simulator.

Features:
- PIN authentication (default PIN 1234, locked after 3 failed attempts)
- Check balance, deposit, withdraw
- Transaction history (saved to disk, so it survives restarts)
- Persistent balance saved to a JSON file
- Change your PIN (menu option 5)
- Non-finite amounts (NaN and infinity) are rejected in deposit and withdraw
- Amounts are rounded to 2 decimal places in deposit and withdraw
- A saved balance that is not a finite, non-negative number (e.g. a
  corrupted balance.json) is ignored and the balance starts at 0
- Balance is saved atomically (write to a temp file, then replace), so a crash mid-save cannot corrupt balance.json and wipe the balance
- Non-string entries in a saved transaction history are ignored on load
- Wrong current-PIN entries in Change PIN count toward the same lockout as failed logins, so the PIN cannot be brute-forced through the change-PIN option
- The starting PIN and max-attempts limit are validated when an ATM is created, so a bad value cannot lock the account instantly or crash the lockout check
- A deposit that would overflow the balance to infinity is rejected, so the saved balance can never become non-finite and reset to 0 on restart
- If saving fails (e.g. a disk error), a deposit, withdrawal or PIN change is rolled back in memory too, so the app never shows a balance, history entry or PIN that was not actually saved
- The balance file path is validated when an ATM is created, so a missing or empty path fails immediately with a clear error instead of crashing later on save
- Changing the PIN to the same PIN is rejected, so a "successful" change always means the PIN actually changed
- `remaining_attempts` reports how many PIN tries are left before lockout, so a menu can warn the user before the account locks
- `mini_statement(limit)` returns only the most recent transactions (newest last), like a real ATM mini statement, instead of the whole history
- `transaction_totals()` summarises total deposits and withdrawals from the history, ignoring malformed saved entries
- `largest_transaction()` reports the single biggest deposit or withdrawal in the history (or None when there is none), ignoring malformed saved entries
- `smallest_transaction()` reports the single smallest deposit or withdrawal in the history (or None when there is none), ignoring malformed saved entries
- `transaction_count(kind=None)` counts valid history entries, optionally only deposits or only withdrawals, ignoring malformed saved entries
- `last_transaction()` returns the most recent valid history entry, or None

"""

import json
import math
import os
import tempfile

DEFAULT_PIN = "1234"
BALANCE_FILE = "balance.json"
MAX_PIN_ATTEMPTS = 3


class ATM:
    def __init__(self, pin=DEFAULT_PIN, balance_file=BALANCE_FILE, max_attempts=MAX_PIN_ATTEMPTS):
        if not isinstance(pin, str) or len(pin) != 4 or not pin.isascii() or not pin.isdigit():
            raise ValueError("PIN must be a 4-digit number.")
        if not isinstance(max_attempts, int) or isinstance(max_attempts, bool):
            raise TypeError("Max attempts must be an integer.")
        if max_attempts < 1:
            raise ValueError("Max attempts must be at least 1.")
        if not isinstance(balance_file, (str, os.PathLike)):
            raise TypeError("Balance file must be a path string.")
        balance_file = os.fspath(balance_file)
        if not balance_file:
            raise ValueError("Balance file must not be empty.")
        self._pin = pin
        self.balance_file = balance_file
        self.max_attempts = max_attempts
        self._failed_attempts = 0
        self.history = []
        self.balance = self._load_balance()

    def _load_balance(self):
        if os.path.exists(self.balance_file):
            try:
                with open(self.balance_file) as f:
                    data = json.load(f)
            except (json.JSONDecodeError, OSError):
                return 0
            if not isinstance(data, dict):
                return 0
            history = data.get("history", [])
            if isinstance(history, list):
                self.history = [entry for entry in history if isinstance(entry, str)]
            saved_pin = data.get("pin")
            if isinstance(saved_pin, str) and len(saved_pin) == 4 and saved_pin.isascii() and saved_pin.isdigit():
                self._pin = saved_pin
            balance = data.get("balance", 0)
            if (
                isinstance(balance, bool)
                or not isinstance(balance, (int, float))
                or not math.isfinite(balance)
                or balance < 0
            ):
                return 0
            return balance
        return 0

    def _save_balance(self):
        data = {"balance": round(self.balance, 2), "history": self.history, "pin": self._pin}
        directory = os.path.dirname(os.path.abspath(self.balance_file))
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".balance-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f)
            os.replace(tmp_path, self.balance_file)
        except BaseException:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    @property
    def locked(self):
        return self._failed_attempts >= self.max_attempts

    @property
    def remaining_attempts(self):
        return max(0, self.max_attempts - self._failed_attempts)

    def authenticate(self, pin):
        if self.locked:
            return False
        if pin == self._pin:
            self._failed_attempts = 0
            return True
        self._failed_attempts += 1
        return False

    def change_pin(self, old_pin, new_pin):
        if self.locked:
            raise ValueError("Account is locked.")
        if old_pin != self._pin:
            self._failed_attempts += 1
            raise ValueError("Current PIN is incorrect.")
        if not isinstance(new_pin, str) or len(new_pin) != 4 or not new_pin.isascii() or not new_pin.isdigit():
            raise ValueError("New PIN must be a 4-digit number.")
        if new_pin == self._pin:
            raise ValueError("New PIN must be different from the current PIN.")
        previous_pin = self._pin
        previous_failed_attempts = self._failed_attempts
        self._failed_attempts = 0
        self._pin = new_pin
        try:
            self._save_balance()
        except BaseException:
            self._pin = previous_pin
            self._failed_attempts = previous_failed_attempts
            raise
        return True

    def check_balance(self):
        return self.balance

    def deposit(self, amount):
        if not isinstance(amount, (int, float)) or isinstance(amount, bool):
            raise TypeError("Amount must be a number.")
        if not math.isfinite(amount):
            raise ValueError("Deposit amount must be a finite number.")
        amount = round(amount, 2)
        if amount <= 0:
            raise ValueError("Deposit amount must be positive.")
        new_balance = round(self.balance + amount, 2)
        if not math.isfinite(new_balance):
            raise ValueError("Deposit amount is too large.")
        previous_balance = self.balance
        self.balance = new_balance
        self.history.append(f"Deposited {amount}")
        try:
            self._save_balance()
        except BaseException:
            self.balance = previous_balance
            self.history.pop()
            raise
        return self.balance

    def withdraw(self, amount):
        if not isinstance(amount, (int, float)) or isinstance(amount, bool):
            raise TypeError("Amount must be a number.")
        if not math.isfinite(amount):
            raise ValueError("Withdrawal amount must be a finite number.")
        amount = round(amount, 2)
        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive.")
        if amount > self.balance:
            raise ValueError("Insufficient funds.")
        previous_balance = self.balance
        self.balance = round(self.balance - amount, 2)
        self.history.append(f"Withdrew {amount}")
        try:
            self._save_balance()
        except BaseException:
            self.balance = previous_balance
            self.history.pop()
            raise
        return self.balance

    def get_history(self):
        return list(self.history)

    def mini_statement(self, limit=5):
        if not isinstance(limit, int) or isinstance(limit, bool):
            raise TypeError("Limit must be an integer.")
        if limit < 1:
            raise ValueError("Limit must be at least 1.")
        return list(self.history[-limit:])

    def transaction_totals(self):
        totals = {"deposited": 0.0, "withdrew": 0.0}
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if not math.isfinite(amount) or amount <= 0:
                continue
            key = "deposited" if parts[0] == "Deposited" else "withdrew"
            totals[key] = round(totals[key] + amount, 2)
        return totals

    def largest_transaction(self):
        largest = None
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if not math.isfinite(amount) or amount <= 0:
                continue
            if largest is None or amount > largest["amount"]:
                largest = {"type": parts[0], "amount": round(amount, 2)}
        return largest

    def average_transaction(self):
        amounts = []
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if not math.isfinite(amount) or amount <= 0:
                continue
            amounts.append(amount)
        if not amounts:
            return None
        return round(sum(amounts) / len(amounts), 2)

    def smallest_transaction(self):
        smallest = None
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if not math.isfinite(amount) or amount <= 0:
                continue
            if smallest is None or amount < smallest["amount"]:
                smallest = {"type": parts[0], "amount": round(amount, 2)}
        return smallest

    def transaction_count(self, kind=None):
        if kind is not None and kind not in ("Deposited", "Withdrew"):
            raise ValueError("Transaction type must be 'Deposited', 'Withdrew' or None.")
        count = 0
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            if kind is not None and parts[0] != kind:
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if not math.isfinite(amount) or amount <= 0:
                continue
            count += 1
        return count

    def net_flow(self):
        """Return total deposits minus total withdrawals.

        Positive means more money went in than came out; malformed
        saved history entries are ignored, like transaction_totals().
        """
        totals = self.transaction_totals()
        return round(totals["deposited"] - totals["withdrew"], 2)

    def history_by_type(self, kind):
        if kind not in ("Deposited", "Withdrew"):
            raise ValueError("Transaction type must be 'Deposited' or 'Withdrew'.")
        entries = []
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] != kind:
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if not math.isfinite(amount) or amount <= 0:
                continue
            entries.append(entry)
        return entries



    def has_sufficient_balance(self, amount):
        return isinstance(amount, (int, float)) and not isinstance(amount, bool) and math.isfinite(amount) and amount > 0 and self.balance >= amount



    def last_transaction(self):
        for entry in reversed(self.history):
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if math.isfinite(amount) and amount > 0:
                return entry
        return None


    def history_summary(self):
        totals = self.transaction_totals()
        return {
            "count": self.transaction_count(),
            "deposited": totals["deposited"],
            "withdrew": totals["withdrew"],
            "net_flow": self.net_flow(),
            "largest": self.largest_transaction(),
            "smallest": self.smallest_transaction(),
            "average": self.average_transaction(),
            "last": self.last_transaction(),
        }

    def median_transaction(self):
        """Return the median valid transaction amount, or None.

        The median is the middle amount once valid deposits and
        withdrawals are sorted, so one unusually large transaction
        does not skew it the way it skews the average. Malformed
        saved history entries are ignored, like the other
        history statistics.
        """
        amounts = []
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if not math.isfinite(amount) or amount <= 0:
                continue
            amounts.append(amount)
        if not amounts:
            return None
        amounts.sort()
        middle = len(amounts) // 2
        if len(amounts) % 2:
            return round(amounts[middle], 2)
        return round((amounts[middle - 1] + amounts[middle]) / 2, 2)


    def transactions_at_least(self, min_amount):
        """Return valid history entries of at least min_amount, oldest first."""
        if isinstance(min_amount, bool) or not isinstance(min_amount, (int, float)):
            raise TypeError("Minimum amount must be a number.")
        if not math.isfinite(min_amount) or min_amount <= 0:
            raise ValueError("Minimum amount must be a positive finite number.")
        entries = []
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if math.isfinite(amount) and amount >= min_amount:
                entries.append(entry)
        return entries

    def first_transaction(self):
        """Return the oldest valid history entry, or None.

        The counterpart to last_transaction(): useful for showing
        when account activity started. Malformed saved history
        entries are skipped, like the other history helpers.
        """
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if math.isfinite(amount) and amount > 0:
                return entry
        return None


    def transactions_at_most(self, max_amount):
        """Return valid history entries of at most max_amount, oldest first.

        The counterpart to transactions_at_least(): useful for
        auditing small everyday deposits and withdrawals without
        the large ones. Malformed saved entries are ignored.
        """
        if isinstance(max_amount, bool) or not isinstance(max_amount, (int, float)):
            raise TypeError("Maximum amount must be a number.")
        if not math.isfinite(max_amount) or max_amount <= 0:
            raise ValueError("Maximum amount must be a positive finite number.")
        entries = []
        for entry in self.history:
            parts = entry.split()
            if len(parts) != 2 or parts[0] not in ("Deposited", "Withdrew"):
                continue
            try:
                amount = float(parts[1])
            except ValueError:
                continue
            if math.isfinite(amount) and 0 < amount <= max_amount:
                entries.append(entry)
        return entries


def main():
    atm = ATM()
    for _ in range(MAX_PIN_ATTEMPTS):
        pin = input("Enter your PIN: ")
        if atm.authenticate(pin):
            break
        print("Wrong PIN. Access denied.")
    else:
        print("Too many failed attempts. Your card has been retained.")
        return
    print("Welcome!")
    while True:
        print("\n1. Check Balance  2. Deposit  3. Withdraw  4. History  5. Change PIN  6. Exit")
        choice = input("Choose an option: ")
        if choice == "1":
            print(f"Balance: {atm.check_balance()}")
        elif choice == "2":
            try:
                amount = float(input("Deposit amount: "))
                print(f"New balance: {atm.deposit(amount)}")
            except (ValueError, TypeError) as e:
                print(f"Error: {e}")
        elif choice == "3":
            try:
                amount = float(input("Withdraw amount: "))
                print(f"New balance: {atm.withdraw(amount)}")
            except (ValueError, TypeError) as e:
                print(f"Error: {e}")
        elif choice == "4":
            for entry in atm.get_history():
                print(entry)
            if not atm.get_history():
                print("No transactions yet.")
        elif choice == "5":
            try:
                old_pin = input("Enter your current PIN: ")
                new_pin = input("Enter your new 4-digit PIN: ")
                atm.change_pin(old_pin, new_pin)
                print("PIN changed successfully.")
            except ValueError as e:
                print(f"Error: {e}")
        elif choice == "6":
            print("Thank you. Goodbye!")
            break
        else:
            print("Invalid option. Try again.")


if __name__ == "__main__":
    main()

