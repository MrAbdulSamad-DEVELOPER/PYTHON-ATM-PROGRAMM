# PYTHON-ATM-PROGRAMM

A simple ATM simulator written in Python.

## Features

- PIN authentication (default PIN: `1234`, locked after 3 failed attempts)
- Check balance
- Deposit and withdraw money
- Transaction history — saved to a JSON file, so it survives restarts
- Balance and transaction history saved to a JSON file so they persist between runs
- Change your PIN (menu option 5, saved to disk so it survives restarts)
- A damaged balance file no longer crashes the app — it starts fresh with a zero balance
- Non-finite amounts (NaN and infinity) are rejected in deposit and withdraw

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
- `test_atm.py` — unit tests (27 tests)
- `balance.json` — created automatically to store the balance and transaction history
