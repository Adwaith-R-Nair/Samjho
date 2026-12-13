# Privacy and security boundaries

**A hidden caption can still be in the record.** Suppose a fictional caller declines and
reports a ₹500 demand. The signed receipt shows the decision and that review is needed.
The full English record can include the caller's exact words. The staff summary can reveal
that a confidential report exists.

Use invented data only. Keep real financial records, identity numbers, account details,
passwords and actual allegations out of the demo. One server process holds the active
sessions. Samjho cannot prove identity or approve a loan.

[Handling data](#data-flow-and-retention) · [Verifying files](#what-leaves-the-browser-during-verification) ·
[Access controls](#controls-and-remaining-risks) · [Recovery](#optional-staff-recovery) ·
[Technical contracts](LLD.md)

## Before sharing a screen

| When | Operator check |
|---|---|
| Before the demo | Use a separate browser profile. On a public build check `/api/status` for `phone.ready`, `record.ready` and `replay.ready` all false. Browser speech can still incur charges when `voice.ready` is true. |
| During the demo | Use a [fictional walkthrough](TESTING.md#local-demonstration-without-keys). Keep access codes, the full record, staff flags and operator terminals off the projector. Treat even a downloaded receipt as sensitive. |
| Before sharing the device | Confirm any authorised test call has ended on the handset. Clear the device tally, close all demo tabs, clear site data and secure or remove test exports. The server can still hold the session. |

## Data flow and retention

| Data | Who can receive it | Lifetime and limits |
|---|---|---|
| Typed and transcribed answers | The running session and its operator. Sarvam processes live speech. Optional [Gemini topic selection](../app/answer.py) sends unfamiliar Hindi or English questions without attaching the loan statement. A question can itself contain sensitive details. | The full record can include raw words. Typed sessions expire after 30 minutes of inactivity. A separate in-memory queue retains up to 500 full records including synthetic examples. Reviewers see summaries, including flags. |
| Typed sample statement | The server parses the fields and returns a lookup token for an accepted example. | Up to 50 checked statements stay in memory. Treat the token as sensitive. It can select the loan across browsers on that worker. Use fictional statements only. |
| Guide and reply lab | Typed questions reach the server. Mic speech goes to Sarvam. The budget slider stays local. | No review entry. A two-turn exercise temporarily keeps the first reply. Standard guide audio is pre-generated from sample text. |
| Real calls | The operator and Twilio receive the destination. Twilio carries call audio. Review can include the last four digits. | Call reservations and cooldowns are process-local. A browser can reconnect to its call history for up to one hour from opening. Provider retention must be reviewed separately. |
| Optional recording | The machine hosting the demo, if recording was explicitly enabled and requested. | Recorded audio is not redacted. Keep recording off. No public replay endpoint is enabled. A separate demo directory is required even on loopback. |
| Wording rehearsal and cost calculator | Anyone looking at the open tab. | Sample A clips only. Do not enter personal details. Aggregate counts and cost estimates stay on the page. Reload before sharing the computer. |
| Signed receipt | The person using the stage, anyone given the file, and any script with access to this site's tab storage. | No transcript, phone, name or report. Figures, scores, decision, review need at close, language and a seal remain sensitive. The seal is a fingerprint of the full record that can link the files. |
| Access code and device tally | Scripts running on this site in the same tab can read tab storage. | Successful access can save the code for reuse. Attempt counts and peak reported latency can survive reload. |
| Optional local recovery | The server stores an encrypted instruction. A local operator needs the dedicated key, file and full seal to look it up. | Up to 500 distinct seals can survive a restart. There is no time-based expiry. [Retention limits](RECOVERY.md#what-the-drill-proves) |

Expired sessions and call history can remain in memory until a later request removes them.
A restart clears active sessions, browser signing secrets, the queue of live tests, call history,
rate counters and statement tokens. Saved files, browser downloads, operator exports and provider
records have separate lifetimes.

## What leaves the browser during verification?

Each path below shows a separate action. **Receipt check** can verify a saved receipt in
the browser without uploading its contents.

```mermaid
flowchart LR
    A["Stage · Verify original"] -->|Full record copy| B["Server checks the chain"]
    C["Review · Verify"] -->|Session ID| D["Server checks its stored record"]
    E["Server · Public key"] -->|Key and issuer mode| F["Receipt check · Verify in browser"]
    G["Saved receipt"] -->|Local file| F
    classDef server fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef local fill:#ffda94,color:#202317,stroke:#bf792c
    class B,D,E server
    class F,G local
```

| Action | What the check establishes | Where to look |
|---|---|---|
| Stage · **Verify original** or **Edit one word** | The server recomputes linked hashes over the uploaded entries and checks the summary and seal. The copy can contain private replies. A full rewrite could produce a consistent chain. | [Record checker](../app/record.py) |
| Review · **Verify** | The worker checks an existing record visible to this reviewer. **Test a staff decision** also checks a proposed step. It never calls anyone, changes the record or sends a report. | [Review rules](../app/records.py) |
| **Open signed receipt** | The summary passes through tab storage when available. The browser fetches the current public key and checks the signature locally. A weekly quote stays in the page. It cannot change the signed choice. | [Browser verifier](../web/proof.js) |

For an independent check, use the issuer's public key obtained separately at the time of issue.
With authorised fictional copies, [the offline verifier](../scripts/verify_receipt.py) can also
compare the signed summary and seal against the full record.

```sh
python scripts/verify_receipt.py receipt.json --key public.txt --record record.json
```

Expect `VALID` for a matching set. `UNVERIFIED` can mean a missing file, a changed document
or the wrong key. Stop relying on the figures until the original files and key can be checked.
Version 1 receipts lack review status. Treat that status as unknown.

## Controls and remaining risks

- A browser's **origin** combines its scheme, hostname and port. [Browser checks](../app/privacy.py)
  reject writes with a mismatched origin. A signed cookie that page scripts cannot read
  (`HttpOnly`) binds typed turns and phone controls to the browser that started them.
  The cookie can be shared within a browser profile. Some clients omit the origin.
  Use HTTPS, trusted proxy settings and network controls for shared deployments.
- With `JUDGE_TOKEN` set, a shared code gates dialling, checking new typed statements and
  access to the full review queue. Enter it in the page and keep it out of links. Without it,
  review results are scoped to this browser's live tests plus synthetic examples. If calls
  are enabled without a code, any visitor with access can request a paid call, subject to
  the consent checkbox, number validation and rate limits. The checkbox cannot prove permission.
- API responses disable storage by caches. Provider logging is reduced. This does not govern
  reverse proxies, browser extensions or external providers. The page at `/classic` uses
  third-party scripts. Use the locally served stage for a controlled demonstration.
- Request limits, session caps, phone rate limits and voice concurrency reduce exposure.
  The shared code does not gate paid browser speech. Use provider quotas and restrict public
  access to just the routes needed. Keep calls and recording off on a public demo. For a
  [controlled phone test](TESTING.md#real-phone-rehearsal), use a temporary route to the same
  worker and require a code. Disable calls immediately if consent or routing is uncertain.
- The owner and supervisor number settings exempt those numbers from per-number and
  per-network limits. They do not restrict calls to those destinations. Global limits still
  apply. The operator must check the destination before every call.
- A valid signature identifies what was signed. A compromised issuer, a wrong transcript
  or a different speaker can still produce a valid signature.
- The default signing key changes on restart. A malformed configured key prevents signing. Persistent
  deployments need managed key storage, an independent public key distribution path,
  rotation history and revocation. The offline verifier needs no private key or network.

## Before any real pilot

Agree lawful purpose, disclosure and consent, borrower identity, safe private access, human
review, an independent grievance route, deletion timelines, access logging and costs with the
participating lender. Suspend any trial after a false agreement or privacy incident. Preserve
only minimum necessary evidence under a defined policy. Existing demo flags are not a live
referral or substitute for a formal disclosure. See [bugs and remaining risks](../bugs.md).

## Optional staff recovery

[Operator-only recovery](RECOVERY.md) is off by default. It adds a local SQLite file outside the
project and a separate key. Each encrypted entry contains the complete seal, decision, step and
channel. A seal can link to a saved receipt. Keep both private. No browser lookup by seal exists.
No recovery of interrupted in-flight work, no protection against database rollback, and no
staff authentication or actual grievance delivery are implied by the staff rehearsal.

## Hosted browser origin

The application uses the service hostname supplied by [Railway](https://docs.railway.com/variables/reference)
to recognise HTTPS on that exact host after TLS termination. The same rule covers browser sockets
and viewer cookies. The application does not infer its public hostname from forwarded headers.
Configure any other reverse proxy explicitly and trust only its known network addresses.
Keep the worker inaccessible from outside the proxy where possible.

## Mutual fund exercise

Use invented amounts. In the SIP lab, the browser sends the fictional plan and typed command
to the server. This differs from the loan calendar, where a slider stays local. The SIP endpoint
rejects unknown fields, non-integer amounts, unsupported ranges, unsupported languages and large
requests. The reply contains model values and predefined wording. Never rely on pattern matching
to remove every possible secret. Use the exercise without personal details.

Speech goes through Sarvam. Investment practice cannot be combined with a recording request,
another practice mode or a selected loan. The application creates no practice transcript,
consent receipt, review entry or trade. The server treats the supplied quiz position as
untrusted practice data. Neither the result nor a supplied plan is evidence of eligibility.
External educational links open only on request and suppress the referrer.
