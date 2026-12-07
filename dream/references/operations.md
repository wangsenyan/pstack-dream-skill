# Dream ledger operations · v0.3

**Installation:** use only top-level `README.md`. **Defaults:** `config/defaults.json`. No second install script or rule store is defined here.

The host obtains a trusted `agent_home` from the runtime config. Installed ledger: `~/.agents/skills/dream-engine/dream.py`. Local CLI is **untrusted observation state**, not an approval/apply authority.

```bash
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" init
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" ingest --file "<host-events.jsonl>"
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" context
# Host calls original pstack skills and runs sandbox experiments before creating this JSON:
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" stage --proposal "inbox/<proposal-id>.json" --run-day "<YYYY-MM-DD>"
python3 "$HOME/.agents/skills/dream-engine/dream.py" --agent-home "<agent_home>" report --day "<YYYY-MM-DD>" --limit 3
```

`proposals/<id>.json` stores the proposal and date in **one atomic record**, avoiding the previous two-file partial-staging bug. Old v0.2 files are read-only visible when accompanied by their original `proposal-meta/<id>.json`. Events are per AGENT and idempotently ingested using an atomic JSONL replace; single-writer execution must be guaranteed by the host.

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
