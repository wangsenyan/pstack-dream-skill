# Dream ledger operations · v0.3

**Installation:** use only top-level `README.md`. **Defaults:** `config/defaults.json`. No second install script or rule store is defined here.

The host obtains a trusted `agent_home` from the runtime config. Installed ledger: `~/.agents/skills/dream-engine/dream.py`. Local CLI is **untrusted observation state**, not an approval/apply authority.

```bash
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" init
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" ingest --file "<host-events.jsonl>"
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" context --run-day "<YYYY-MM-DD>" --timezone "<host-IANA-timezone>"
# Host calls original pstack skills and runs sandbox experiments before creating this JSON:
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" stage --proposal "inbox/<proposal-id>.json" --run-day "<YYYY-MM-DD>" --timezone "<host-IANA-timezone>"
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" report --day "<YYYY-MM-DD>" --limit 3
```

`proposals/<id>.json` stores the proposal and date in **one atomic record**, avoiding the previous two-file partial-staging bug. Old v0.2 files are read-only visible when accompanied by their original `proposal-meta/<id>.json`. Events are per AGENT and idempotently ingested using an atomic JSONL replace; single-writer execution must be guaranteed by the host.

### Issue scope and event contract

This is issue scope contract **v1**. New events and proposals follow the fields below; historical records remain readable without being rewritten or treated as scope-verified.

`--run-day` is the host-local date when the scheduled run started. Freeze it for context, staging, report and retries. `review_day` is its previous calendar day, not the preceding 24 hours. Use `schedule.timezone` when it is an IANA name; when it is `host`, supply the host-attested `--timezone`. An override must not disagree with a configured IANA name. Do not infer timezone from the CLI machine.

Keep events in the existing `events.jsonl`. Each structured event has:

| Field | Meaning |
|---|---|
| `id`, `agent_id`, `summary` | Existing event identity, AGENT isolation and concise description. An event ID is immutable; conflicting retries fail without partial ingestion |
| `kind` | `issue` for an explicitly user-raised problem; `context` for directly related background |
| `issue_id` | Host-assigned grouping key for the same problem. Repeated feedback has distinct event IDs but shares this key; do not merge independent problems |
| `occurred_at` | Original message timestamp in ISO 8601 with UTC offset; never ingestion time or file modification time |
| `source_ref` | Host-verifiable original conversation/message reference, not a generated citation |
| `role` | `user`, `assistant` or `tool`; issue events must be `user` |
| `quote` | Required for an issue: the relevant user words, with secrets redacted |
| `relation` | Required for context: why this background explains the referenced problem |

The host reads the original conversations, identifies explicit problems/corrections and assigns groups. Routine messages, isolated tool failures and model-inferred risks are not automatically issues. Already-resolved issues still qualify. Classification, grouping and relatedness are semantic judgments; the CLI validates structure and references but cannot authenticate them.

`context` groups issue events whose timestamps fall on `review_day` after conversion to the host timezone. It returns related `context` events separately; those may be from another date. Background for other issue groups is excluded. Legacy events without `kind` remain stored but cannot become targets automatically. Do not relabel old summaries without checking their original messages. If the selected material exceeds `--limit`, the command fails instead of silently dropping problems. Increase the limit within supported bounds or reduce unrelated background at its source; do not lower the accepted coverage requirement.

No selected issues means no broad audit to fill the run. The host reports source coverage separately: an empty issue list does not prove all conversations were available. Missing metadata or source access must be disclosed, not fabricated. A checkpoint may prevent duplicate ingestion but must not omit issues already ingested for the selected day.

New proposals require a unique, nonempty `source_event_ids` list. Every ID must reference one of the selected issue events for the same AGENT and review day; background and other dates are rejected. Multiple feedback messages can support one proposal. The atomic proposal record retains `review_day`, timezone and source-event snapshots so reports can show original references and quotes without reclassifying history. Existing proposals without source binding stay read-only compatible and are labeled accordingly in reports. Their existence does not prove compliance with the new scope.

This scope contract does not replace sandbox experiments, artifact verification, human approval or delivery. The host checks that the proposed change and every expanded investigation remain directly related to its source issues. Merely attaching a valid event ID does not make an unrelated proposal acceptable.

`verification.status` in proposal JSON is *AGENT-reported*, not authoritative, even when `passed`. Actual host-independent verification must occur before formal application. Artifact bytes are hashed during staging, and should be validated again by the host at approval and apply.

For rule proposals: pass only native `rule_source.source_id`, `source_version`, and `consumer_agent_ids` + discovery provenance. Dream does **not** resolve or write the rule source; the host must recheck original source ID/version, its consumers, independent evidence and human decision. Different original sources require separate proposals.

### Host-observed feedback (audit only)

After host-authenticated human feedback, the host may write the following **input record** into `inbox/feedback-001.json`: `{"id":"feedback001","proposal_sha256":"<sha256>","decision":"approve","host_receipt_ref":"<real-host-receipt-id>"}`. Then:

```bash
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" record-feedback --proposal-id "<proposal-id>" --receipt "inbox/feedback-001.json"
```

Feedback is append-only and **explicitly marked `unverified-by-ledger`**. This input record is not authenticated by Dream and cannot be used by Dream to authorize change. The host MUST verify its own original receipt, principal and artifact SHA in its native execution system.

### Monthly channel registry

```bash
python3 "$HOME/.agents/skills/dream-engine/channels.py" --agent-home "<agent_home>" resolve --month "<YYYY-MM>"
# Only after the host verifies/creates the real session:
python3 "$HOME/.agents/skills/dream-engine/channels.py" --agent-home "<agent_home>" bind --source host-created --month "<YYYY-MM>" --session-id "<host-session-id>"
```

Immediately after reflection ends, the same native scheduled run generates and sends the report using the host-local run-start date, then records the real message ID with idempotency key `{agent_id}:{report_day}:{report_sha256}`. Native schedules and session sending are not implemented inside Dream.
