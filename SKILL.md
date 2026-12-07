---
name: pstack-dream
version: 0.3.0
description: "Portable nightly improvement using original pstack, host-native capabilities, isolated AGENT state and human-approved changes."
---

# pstack Dream

Original pstack is bundled **without edits** under `vendor/pstack/`. The portable Dream extension lives under `dream/`. Read `README.md` for the **only installation procedure** and `config/defaults.json` for authoritative defaults.

Use the host AGENT's original scheduler (one daily job at `config.schedule.dream_at`; report and send immediately after reflection in the same run), model/tool calls, rule lookup, sessions and authenticated approval. Never create replacement infrastructure or a second public/private rule store. A rule is shared only when the **same existing source** is consumed by multiple AGENTs; similar texts are not a shared source.

Each AGENT stores only its own Dream events/proposals/reports in the host-isolated home. No unapproved code/rule modification, no self-authorized approval, no unsupported claims of tests or isolation. Original pstack playbooks supply the reasoning process; Dream supplies observation and audit only. Host performs independent proof and binds human consent to exact artifact versions before changing anything persistent.

Nightly reflection starts from issues explicitly raised by the user in the previous host-local calendar day's conversations. Related evidence may cross dates or modules, but each investigation and proposal must serve a selected issue. Keep the existing analysis, sandbox verification and approval workflow; do not expand into unrelated repository, skill or rule audits. Follow `dream/SKILL.md` and its event contract for source binding.
