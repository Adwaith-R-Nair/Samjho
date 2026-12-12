# Recover a review instruction after restart

A refusal can close a request while a separate private report still needs protection.
The normal [review queue](http://127.0.0.1:7860/lender) lives in memory. If the server
restarts, an operator with a saved full seal and a separate local key can check how one
completed test ended. Recovery is off by default. Only use invented data.

## Run the drill

From the project root, run this in PowerShell.

```powershell
.venv/Scripts/python -B scripts/recovery_drill.py
```

The drill uses temporary storage and a new random key. A child process runs the normal
typed conversation with fictional figures, a private report and a refusal. It exits
abruptly after close. A separate process looks up the exact seal. The expected result
is `NO | protect`. Close the request, restrict the concern to an independent grievance
officer and make no contact. The temporary directory is removed on normal completion.
No network, existing credentials, handset, participant or customer data is needed.

## Opt in for local testing

Create a dedicated, access-restricted local directory outside this checkout.
Supply **both** settings to the server and the operator's lookup command through the
environment. The operator command does not read an environment file.

| Setting | Meaning |
|---|---|
| `SAMJHO_REVIEW_DIR` | Absolute path of that existing private directory. Keep it out of web roots, shares and source control. |
| `SAMJHO_REVIEW_KEY` | Standard base64 of 32 random bytes, stored separately. Use a dedicated key for each directory. |

For a disposable laptop test, this PowerShell example creates a fresh folder under the
current profile and sets the key without displaying it. Run once and keep that shell open.
Use an operator secret store for longer use. Losing the key prevents lookup.

```powershell
$folder = Join-Path $env:LOCALAPPDATA ("Samjho-" + [guid]::NewGuid().ToString("N"))
$env:SAMJHO_REVIEW_DIR = (New-Item -ItemType Directory -Path $folder).FullName
$bytes = [byte[]]::new(32)
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$env:SAMJHO_REVIEW_KEY = [Convert]::ToBase64String($bytes)
$rng.Dispose()
[Array]::Clear($bytes, 0, $bytes.Length)
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 7860
```

Complete an invented typed session on [Stage](http://127.0.0.1:7860/stage).
Copy the 64 lowercase hexadecimal characters of the full seal from the verified receipt.
Keep the seal private. The short preview in Review cannot identify a record for recovery.
Stop the server with Ctrl+C. In the same shell, run this command.

```powershell
$seal = Read-Host "Full test seal"
.venv/Scripts/python -B scripts/recover_handoff.py $seal
```

The command prints the channel, decision and instruction at close. The seal is passed as a
command argument, so use a private operator machine. Keep the result off the projector.
A missing, expired or unreadable match returns `UNAVAILABLE` and exit code 1. Stop and
reconcile independently. There is no browser endpoint to browse or restore saved rows.

## What the drill proves

- After a verified live test closes, the optional store writes only its full seal, decision,
  next step and channel. Scripted examples and the reply lab stay outside the store.
- SQLite keeps the latest 500 distinct seals in `handoffs.sqlite3`. Each fixed-size row
  uses AES-256-GCM with a random nonce and authenticates its row number. Order, row count
  and filesystem metadata remain visible. The instruction itself can be sensitive.
- Failed writes leave the original record intact. The handoff rehearsal checks the stored
  instruction again when enabled. A missing or inconsistent match blocks that rehearsal.
  The signed receipt describes the decision and review status at close. It does not certify
  that storage succeeded, an officer responded or the case was resolved.
- The drill covers exit **after commit**. It cannot restore a call interrupted before close,
  a lost transcript, the browser queue or a signing key. It cannot detect all deletions or
  rollback to an older valid database. Anyone with the local key and file could rewrite
  entries. The bound on rows provides neither a time limit nor guaranteed secure erasure.
- No automatic contact, loan approval, staff authentication or delivery to a grievance
  officer occurs. Real operations would need authorised access, retention and deletion
  controls, a durable record of later actions, monitoring and independent reconciliation.
