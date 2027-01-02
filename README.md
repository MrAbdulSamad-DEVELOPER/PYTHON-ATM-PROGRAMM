# PYTHON-ATM-PROGRAMM

A simple ATM simulator written in Python.

## Features

- PIN authentication (default PIN: `1234`, locked after 3 failed attempts)
- PINs must be 4 ASCII digits — non-ASCII digit characters (e.g. superscripts) are rejected
- Check balance
- Deposit and withdraw money
- Transaction history — saved to a JSON file, so it survives restarts
- Balance and transaction history saved to a JSON file so they persist between runs
- Change your PIN (menu option 5, saved to disk so it survives restarts)
- A damaged balance file no longer crashes the app — it starts fresh with a zero balance
- Non-finite amounts (NaN and infinity) are rejected in deposit and withdraw
- Amounts are rounded to 2 decimal places, so depositing 0.1 three times gives exactly 0.3
- A saved balance that is not a finite, non-negative number (e.g. a tampered balance file) is ignored and the balance starts at 0
- Balance is saved atomically, so an interrupted save cannot corrupt the file and wipe the balance
- Wrong current-PIN entries in Change PIN count toward the same 3-attempt lockout as failed logins
- The starting PIN must be 4 ASCII digits and the max-attempts limit a positive integer, checked when the ATM is created
- A deposit that would overflow the balance to infinity is rejected, so the saved balance can never reset to 0 on restart
- If saving fails, a deposit, withdrawal or PIN change is rolled back in memory too, so the app never shows a change that was not actually saved
- Changing the PIN to the same PIN is rejected, so a successful change always means the PIN actually changed
- `remaining_attempts` reports how many PIN tries are left before lockout, so a menu can warn the user before the account locks
- `mini_statement(limit)` returns only the most recent transactions (newest last), like a real ATM mini statement
- `transaction_totals()` summarises total deposits and withdrawals from the history, ignoring malformed saved entries
- `average_transaction()` reports the mean deposit/withdrawal amount in the history (or `None` when there is none), ignoring malformed saved entries
- `largest_transaction()` reports the single biggest deposit or withdrawal in the history (or `None` when there is none), ignoring malformed saved entries
- `smallest_transaction()` reports the single smallest deposit or withdrawal in the history (or `None` when there is none), ignoring malformed saved entries
- `history_by_type(kind)` returns only the deposits or only the withdrawals from the history, ignoring malformed saved entries; any other kind is rejected
- `transaction_count(kind=None)` counts valid history entries, optionally only deposits or only withdrawals, ignoring malformed saved entries; any other kind is rejected
- `net_flow()` returns total deposits minus total withdrawals, ignoring malformed saved entries
- The balance file path is validated when the ATM is created, so a missing or empty path fails immediately with a clear error
- `has_sufficient_balance(amount)` checks whether a valid positive amount is covered by the current balance
- `last_transaction()` returns the most recent valid history entry, or `None` when there is none
- `history_summary()` returns count, totals, net flow, largest, smallest, average and last transaction in one dict, ignoring malformed saved entries
- `median_transaction()` returns the median valid deposit/withdrawal amount (or `None` when there is none), so one unusually large transaction does not skew it like the average; malformed saved entries are ignored
- `transactions_at_least(min_amount)` returns only the valid history entries of at least that amount (oldest first), for finding large deposits and withdrawals; malformed saved entries are ignored and the minimum must be a positive finite number
- `first_transaction()` returns the oldest valid history entry (or `None` when there is none), showing when account activity started; malformed saved entries are ignored
- `transactions_at_most(max_amount)` returns only the valid history entries of at most that amount (oldest first), for auditing small everyday deposits and withdrawals; malformed saved entries are ignored and the maximum must be a positive finite number

## Run it

```bash
python atm.py
```

## Run the tests

```bash
python -m unittest test_atm.py -v
```

## Project structure

- `atm.py` — the ATM class and the command-line menu
- `test_atm.py` — unit tests (83 tests)
- `balance.json` — created automatically to store the balance and transaction history
