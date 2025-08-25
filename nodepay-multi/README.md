## NodePay token extractor (multi-account)

- Reads accounts from `accounts.csv` (columns: `email,password,label`).
- Opens `https://app.nodepay.xyz/`, performs a best-effort login, and searches for token-like values in localStorage/sessionStorage/cookies.
- Writes/updates `tokens.xlsx` with columns: `email, token, label, updated_at, note`.

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# optional (browser binaries)
python -m playwright install
```

### Usage

```bash
python -m src.main extract --accounts-file accounts.csv --excel tokens.xlsx --headless
```

Options:
- `--token-keys`: repeatable; custom storage keys to check (e.g., `--token-keys authToken --token-keys jwt`).
- `--timeout-sec`: wait time per account.

### Accounts CSV example

```csv
email,password,label
user1@example.com,secret,acc1
user2@example.com,secret,acc2
```

### Notes
- The login flow on NodePay may involve OAuth/wallets. The script uses generic heuristics; if credentials do not apply, open a non-headless session and log in once so that the app stores a token, then rerun extraction.
- Tokens are overwritten by email. `note` indicates `updated`, `unchanged`, or `not_found`.