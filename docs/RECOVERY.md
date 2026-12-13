# Recover a review instruction after restart

**The caller said no and reported a payment demand. Then the server restarted.** A local
operator can recover two facts about the saved test. The refusal stands and the separate
report still needs protection. Recovery is off by default. Use invented data only.

The [review queue](http://127.0.0.1:7860/lender) lives in memory. Only an encrypted
instruction can survive through this feature. To find it, the operator needs the local
database, its separate key and the **full seal**, the 64-character fingerprint of the
completed record. There is no browser lookup or queue restore.

[Run the drill](#run-the-drill) · [Interpret the output](#read-the-result) ·
[Set up a local test](#opt-in-for-local-testing) · [Limits](#what-the-drill-proves) ·
[Security](SECURITY.md#optional-staff-recovery)

## Run the drill

From the project root, run this in PowerShell.

```powershell
.venv/Scripts/python -B scripts/recovery_drill.py
```

The [drill](../scripts/recovery_drill.py) uses temporary storage and a new random key.
It requires no network, existing credentials, handset or participant. The writer exits
abruptly **after** it saves the instruction. A fresh process reads the file. The drill
removes the temporary directory on normal completion.

```mermaid
flowchart TD
    A["Writer · Fictional typed refusal and report"] --> B["Verify the closed record"]
    B --> C["Save the encrypted instruction in SQLite"]
    C --> D["Writer exits · In-memory queue is gone"]
    D --> E["Reader · Open database with the recovery key"]
    E --> F{"All rows readable and full seal found?"}
    F -->|Yes| G["NO + protect · Keep the report private"]
    F -->|No| H["UNAVAILABLE · Stop and reconcile"]
    classDef saved fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef caution fill:#ffda94,color:#202317,stroke:#bf792c
    class C,G saved
    class D,H caution
```

The expected final lines come from [the operator command](../scripts/recover_handoff.py).

```text
At close | typed | NO | protect
Respect the refusal and close the request.
Independent grievance officer only. Keep the separate concern confidential. No contact or approval.
```

## Read the result

Read the decision and staff instruction together. For the drill, **Restrict the report**
matches the pair in the [staff exercise](http://127.0.0.1:7860/lender). **Close on refusal**
alone misses the report. These [synthetic cases](../tests/test_handoff.py) show why.

| Decision | Instruction | Meaning at close |
|---|---|---|
| `NO` | `close` | Respect a refusal with no confidential hold. |
| `NO` | `protect` | Close the request and keep the separate report confidential. |
| `LATER` | `protect` | Wait for the caller to return and keep the report confidential. |
| `INCOMPLETE` | `stop` | A session ended early without a confidential hold. Do not proceed. |
| `YES` | `clarify` | A question, concern or fact still needs a person. |
| `YES` | `file` | File a clear check only. No loan approval follows. |

### Which evidence do you have?

| Check | What success establishes | What can still fail |
|---|---|---|
| Stage or Review record check | The checked entries and summary agree with their seal. | A full rewrite can create a new, consistent chain. |
| Signed receipt | The issuer signed a summary, including the seal and, in version 2, the review need at close. | Identity, transcript accuracy and the later handling of a report remain unverified. |
| Operator lookup | A saved instruction for that full seal can still be read with the local recovery key. | An older database may omit newer work. The result says nothing about later staff action. |

### When lookup fails

A lookup that prints `UNAVAILABLE` exits with code 1. **Stop and reconcile independently.**
Do not infer a decision, initiate contact or approve anything. The operator command deliberately
gives the same result for a missing seal, an evicted entry, an unreadable row or the wrong key.

1. Check the original verified receipt for the full lowercase seal. Review shows only the
   first 16 characters.
2. Confirm that the operator is using the original private directory and its matching recovery
   key. The receipt's public key cannot decrypt the database. Avoid changing either setting in place.
3. If the lookup remains unavailable, preserve the original record under the agreed retention
   policy. A verified receipt cannot reveal which instruction was saved.

## Opt in for local testing

Create a dedicated, access-restricted local directory outside this checkout.
Supply **both** settings to the server and the operator's lookup command through the
environment. The operator command does not read an environment file.

| Setting | Meaning |
|---|---|
| `SAMJHO_REVIEW_DIR` | Absolute path of that existing private directory. Keep it out of web roots, shares and source control. |
| `SAMJHO_REVIEW_KEY` | Standard base64 of 32 random bytes, stored separately. Use a dedicated key for each directory, independent of the receipt signing key. |

The [review queue](../app/records.py) records a storage status for each verified live test.
Changing the key in place does not migrate existing rows.

| Status | What happens in Review |
|---|---|
| `off` | Both settings are absent. Staff practice checks the in-memory record only. |
| `saved` | The write succeeded. Staff practice still checks the saved decision, step and channel against the record. A mismatch blocks the exercise. |
| `unavailable` | Configuration or storage failed. The original decision remains intact. Review shows **Storage failed** and blocks the exercise. |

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

Complete the [typed correction and refusal](TESTING.md#check-a-correction-and-refusal) in
a clean local environment with calls and recording off. Use **Type instead** for a fresh
session. A scripted example creates no saved instruction. Confirm **Encrypted handoff saved
at close** in Review. Copy the 64 lowercase hexadecimal characters of the full seal from the
verified receipt while the original signing key is available. Keep the seal private.
Stop the server with Ctrl+C. In the same shell, run this command.

```powershell
$seal = Read-Host "Full test seal"
.venv/Scripts/python -B scripts/recover_handoff.py $seal
```

The command prints the channel, decision and instruction at close. The seal is passed as a
command argument, so use a private operator machine. Keep the result off the projector.
If the command fails, follow [the lookup checks](#when-lookup-fails).
The manual example leaves its local directory behind. Remove the disposable data according to
your retention policy and close the test shell when finished. The automated drill cleans up its own directory.

## What the drill proves

- After a verified live test closes, the optional store writes only its full seal, decision,
  next step and channel. Scripted examples and the reply lab stay outside the store.
- The [SQLite database](../app/recovery.py) keeps the latest 500 distinct seals in `handoffs.sqlite3`.
  Each fixed-size entry uses AES-256-GCM encryption with a fresh random value called a nonce.
  The integrity check includes the row number. Order, row count
  and filesystem metadata remain visible. Lookup checks every retained row. One unreadable
  row can make the whole window unavailable. The instruction itself can be sensitive.
- Failed writes leave the original record intact. The handoff rehearsal checks the stored
  instruction again when enabled. A missing or inconsistent match blocks that rehearsal.
  The signed receipt describes the decision and review status at close. It does not certify
  that storage succeeded, an officer responded or the case was resolved.
- The drill covers exit **after the database saves the instruction**. It cannot restore a call interrupted before close,
  a lost transcript, the browser queue or a signing key. It cannot detect all deletions or
  rollback to an older valid database. Anyone with the local key and file could rewrite
  entries. The bound on rows provides neither a time limit nor guaranteed secure erasure.
- No automatic contact, loan approval, staff authentication or delivery to a grievance
  officer occurs. Real operations would need authorised access, retention and deletion
  controls, a durable record of later actions, monitoring and independent reconciliation.

The [recovery tests](../tests/test_recovery.py) cover disabled storage, wrong keys, unreadable
data, eviction, failed writes and the staff recheck. Run them locally with
`python -m pytest -q tests/test_recovery.py tests/test_handoff.py`.
