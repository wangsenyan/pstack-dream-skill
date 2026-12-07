# Host adapter contract (v0.3)

Installation procedure is defined **only** by bundle `README.md` section 1. Defaults are **only** in `config/defaults.json`. This file describes required host-native functions, not a second implementation.

| Function | Host supplies | Security / result contract |
|---|---|---|
| `identity` | Verified `host_id`, optional `instance_id`, current home, timezone | Tenant identity is not inferred from a user- or model-authored string |
| `read_events` | Current AGENT task logs, corrections, tests and durable read checkpoint | No cross-AGENT data, no secrets, checkpoint advances only on success |
| `find_effective_rules` | Original rule `source_id`, immutable source version, actual consumer AGENT IDs, provenance | Same source + multiple consumers = shared; single = private; unknown = blocked for edits; no scanning other agents' private data |
| `invoke_pstack` | Original skill discovery and invocation; relative docs resolvable | Keep upstream unmodified, verify actual skill-loader behavior |
| `run_isolated` | Isolated workspace, real commands, exit codes, immutable artifact digests | OS/sandbox/IAM prevents reading other AGENT data or writing formal projects |
| `native_scheduler` | Read/update one stable daily job, return its actual ID | Trigger at config.schedule.dream_at in host local timezone; reflection → report → delivery in the same run, with no separate report timer |
| `native_session` | Current active ID; new month session ID; send message with delivery ID | First month bind active, next months create new; verify ownership, deduplicate by report digest |
| `authenticated_review` | Actual human principal, decision, proposal digest and version, immutable receipt | Agent messages, `--actor`, CLI files and self-attestations alone are not approval |
| `independent_verify` | Independent test/observation records with provenance | Do not trust the proposal's `verification.status` as authorization |
| `apply_original_source` | Native commit/edit/apply and regression + rollback | Revalidate approval, verification, current source SHA/version and affected consumers *at apply time* |

## Ownership and trust boundary

Dream owns only its per-AGENT **events, proposals, reports, and audit references**. All other listed capabilities are host-owned. The Dream CLI contains no authorization, rule creation, rule publishing or production-apply API. Recording a review receipt reference is audit only and can never activate a change. Cross-AGENT isolation requires different OS principals, sandboxes or IAM boundaries; directory names are not access control.

## Norm classification

`rule_source.source_id` denotes one canonical existing rule source, `source_version` pins the version, and `consumer_agent_ids` lists host-reported actual consumers. One consumer = private, two or more = shared, none/unknown = pending discovery. The host re-verifies all fields before approval or application. No `shared_dir`, `private_file`, `common.md`, or content-based promotion system exists in this Skill.

## Failure behavior

No host-native scheduler, session, identity, rule source inventory, independent verification or human approval → status `BLOCKED` for that capability, **never** silently substitute a local service or model claim. Strong isolation not proven → `UNVERIFIED`; do not claim `ACTIVE`.
