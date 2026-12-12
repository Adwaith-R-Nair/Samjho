# Privacy and security boundaries

Samjho is a single-process demonstration. Do not enter real financial records, identity numbers,
account details, passwords or actual allegations. It does not approve loans or prove identity.
The [LLD](LLD.md) lists the channels and data structures.

## Data flow and retention

| Data | Who can receive it | Lifetime and limits |
|---|---|---|
| Typed and transcribed answers | Running session and its operator. Selected unexpected Hindi or English questions may reach Gemini if configured. | The full record can include raw words. Typed sessions expire after inactivity. A separate in-memory review store retains up to 500 records. An exported copy remains on the device. |
| Guide and lab | Typed questions reach the server. Mic speech goes to Sarvam. The budget slider stays local. | No review entry. A two-turn exercise temporarily keeps the first reply. Standard guide audio is pre-generated from sample text. |
| Real calls | Twilio receives the destination and carries call audio. Sarvam processes speech. | Call reservations, cooldowns and watcher state are process-local. External provider retention must be reviewed independently. |
| Optional recording | The machine hosting the demo, if recording was explicitly enabled and requested. | Recorded audio is not redacted. Keep recording off. No public replay endpoint is enabled. A separate demo directory is required even on loopback. |
| Wording rehearsal and cost calculator | Anyone looking at the open tab. | Sample A clips only. Do not enter personal details. Aggregate counts and cost estimates stay on the page. Reload before sharing the computer. |
| Signed receipt | The person using the stage, anyone given the file, and any script with the same origin and tab storage access. | No transcript, phone, name or report. Figures, scores, decision, review need at close, language and a seal remain sensitive. Close shared tabs, protect downloads and delete exports when no longer needed. |

## Controls and remaining risks

- Browser writes reject a mismatched Origin. A signed HttpOnly cookie binds a typed or phone
  session to its initiating browser. Keep cookies across requests. A caller with a valid cookie
  is not an authenticated borrower. Origin-less clients exist. Use TLS, trusted proxy settings
  and network controls for any shared deployment.
- The optional demo code covers dialling, typed statements and broad review. It is entered in
  the page. Keep it out of links. With no code, review results are scoped to this browser's live
  tests plus synthetic examples. Treat the operator screen as sensitive.
- API responses disable storage by caches. Provider logging is reduced. This does not govern
  reverse proxies, browser extensions or external providers. The classic landing page uses
  third-party scripts. Use the locally served stage for a controlled demonstration.
- Bound request sizes, session counts, phone rate limits and voice concurrency reduce exposure.
  Public speech access with a configured key still costs money. Use upstream quotas and a
  protected network. Disable phone calls immediately if consent or routing is uncertain.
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
