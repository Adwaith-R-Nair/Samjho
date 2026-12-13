# Privacy and security boundaries

Samjho is a single-process demonstration. Do not enter real financial records, identity numbers,
account details, passwords or actual allegations. It does not approve loans or prove identity.
The [LLD](LLD.md) lists the channels and data structures.

## Data flow and retention

| Data | Who can receive it | Lifetime and limits |
|---|---|---|
| Typed and transcribed answers | Running session and its operator. Sarvam processes live speech. If configured, Gemini receives selected unexpected Hindi or English questions, which can include spoken details. Its task is topic selection. The statement is not attached. | The full record can include raw words. Typed turns expire after 30 minutes of inactivity. A separate in-memory queue retains up to 500 full records including synthetic examples. Reviewers see summaries, including flags. |
| Typed sample statement | The server parses the fields and returns a lookup token for an accepted example. | Up to 50 checked statements stay in memory. Treat the token as sensitive. It can select the loan across browsers on that worker. Use fictional statements only. |
| Guide and reply lab | Typed questions reach the server. Mic speech goes to Sarvam. The budget slider stays local. | No review entry. A two-turn exercise temporarily keeps the first reply. Standard guide audio is pre-generated from sample text. |
| Real calls | The operator and Twilio receive the destination. Twilio carries call audio. Review can include the last four digits. | Call reservations and cooldowns are process-local. A browser can reconnect to its call history for up to one hour from opening. Provider retention must be reviewed separately. |
| Optional recording | The machine hosting the demo, if recording was explicitly enabled and requested. | Recorded audio is not redacted. Keep recording off. No public replay endpoint is enabled. A separate demo directory is required even on loopback. |
| Wording rehearsal and cost calculator | Anyone looking at the open tab. | Sample A clips only. Do not enter personal details. Aggregate counts and cost estimates stay on the page. Reload before sharing the computer. |
| Signed receipt | The person using the stage, anyone given the file, and any script with the same origin and tab storage access. | No transcript, phone, name or report. Figures, scores, decision, review need at close, language and a seal remain sensitive. Close shared tabs, protect downloads and delete exports when no longer needed. |
| Access code and device tally | Scripts running on this origin in the same tab can read tab storage. | Successful access can save the code for reuse. Attempt counts and peak reported latency can survive reload. Clear the tally and close all demo tabs before handing over a device. |

These limits describe application behaviour. Expired sessions and call history can remain in memory
until a later request prunes them. Closing a tab leaves the server queue intact. A shared browser
profile can still carry the viewer cookie. Use a separate operator profile and clear site data after a demo.

## What leaves the browser during verification?

- **Verify original** and **Edit one word** on Stage send a full record copy to the server
  for a hash-chain check. The copy can contain private responses, even when the caption was hidden.
- **Open signed receipt** passes the summary through tab storage when available. The receipt
  checker fetches the server public key, verifies the file locally and keeps the weekly comparison
  in the page. The new amount is an unsigned projection and cannot change the signed choice.
- The review queue checks a record already on the server. Its staff exercise does not place a
  call, alter the record or send the report. A protected routing instruction is still sensitive.

## Controls and remaining risks

- Browser writes reject a mismatched Origin. A signed HttpOnly cookie binds a typed or phone
  session to its initiating browser. Keep cookies across requests. A caller with a valid cookie
  is not an authenticated borrower. Origin-less clients exist. Use TLS, trusted proxy settings
  and network controls for any shared deployment.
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
- A full record can be rewritten with a fresh self-consistent hash chain. Verify a matching
  signed receipt against an independently trusted public key. A compromised issuer, a wrong
  transcript or a different speaker can still produce a valid signature.
- The default issuer is temporary. A malformed configured key prevents signing. Persistent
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
