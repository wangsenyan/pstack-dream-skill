#!/usr/bin/env python3
"""Dream's *untrusted* evidence/proposal ledger. No approval or application authority.

The AGENT host owns identity, real verification, approval, rule sources and execution.
A host must not treat output from this CLI as an authorization token.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

KEY = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
SHA = re.compile(r'^[a-f0-9]{64}$')


def fail(message):
    raise ValueError(message)


def valid_id(value):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        fail('Invalid ID: 1-64 ASCII letters/digits/_/-; starts with a letter/digit')
    return value


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def atomic_bytes(path, content):
    """Single-file, atomic replacement; host must serialize writers for an AGENT."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(path.name + f'.tmp-{uuid.uuid4().hex}')
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def atomic_json(path, obj):
    atomic_bytes(path, json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8') + b'\n')


def immutable_json(path, obj):
    """Publish a complete immutable record atomically using a same-fs hard link."""
    content = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8') + b'\n'
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(path.name + f'.tmp-{uuid.uuid4().hex}')
    with os.fdopen(os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        try:
            os.link(tmp, path)
        except FileExistsError:
            if path.is_symlink() or path.read_bytes() != content:
                fail('Existing immutable record differs: ' + path.name)
            return False
    finally:
        tmp.unlink(missing_ok=True)
    return True


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')


def valid_day(value):
    if not isinstance(value, str) or len(value) != 10 or dt.date.fromisoformat(value).isoformat() != value:
        fail('Expected report-day YYYY-MM-DD')
    return value


def home_config(home):
    # This verifies consistency only. Actual caller/tenant authorization is host-owned.
    if home.is_symlink() or not home.is_dir():
        fail('AGENT home must be an existing directory, not a symlink')
    config = read_json(home / 'config.json')
    if config.get('schema_version') != 2:
        fail('Expected v0.3 config schema; run scripts/setup.py for this AGENT')
    ident = config.get('runtime', {})
    if Path(ident.get('agent_home', '')).expanduser().resolve() != home.resolve():
        fail('AGENT home disagrees with host config')
    valid_id(ident.get('agent_id', ''))
    return config


def inside(home, relative):
    if not isinstance(relative, str) or not relative:
        fail('Workspace-relative path required')
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts or rel == Path('.'):
        fail('Path must stay inside AGENT workspace')
    path = (home / rel).resolve()
    if not path.is_relative_to(home.resolve()):
        fail('Path escapes AGENT workspace')
    return path


def event_time(row, ident):
    if not isinstance(row, dict) or row.get('agent_id') != ident:
        fail('Cross-AGENT event rejected')
    valid_id(row.get('id'))
    if not isinstance(row.get('summary'), str) or not row['summary'].strip():
        fail('Event summary required')
    if row.get('kind') in (None, ''):
        return None
    if row['kind'] not in ('issue', 'context'):
        fail('Event kind must be issue or context; historical unclassified events remain unselected')
    valid_id(row.get('issue_id'))
    if not isinstance(row.get('source_ref'), str) or not row['source_ref'].strip():
        fail('Event source_ref required')
    if row.get('role') not in ('user', 'assistant', 'tool'):
        fail('Event role must be user, assistant or tool')
    field = 'quote' if row['kind'] == 'issue' else 'relation'
    if not isinstance(row.get(field), str) or not row[field].strip():
        fail('Event ' + field + ' required')
    if row['kind'] == 'issue' and row['role'] != 'user':
        fail('Only an explicit user issue may be a review target')
    if not isinstance(row.get('occurred_at'), str):
        fail('Event occurred_at must be an ISO timestamp with timezone')
    timestamp = dt.datetime.fromisoformat(row['occurred_at'])
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        fail('Event occurred_at must include timezone')
    return timestamp


def scoped_events(home, ident):
    path = inside(home, 'events.jsonl')
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text('utf-8').splitlines() if line.strip()]
    for row in rows:
        event_time(row, ident)
    return rows


def review_scope(home, ident, run_day, timezone):
    day = dt.date.fromisoformat(valid_day(run_day))
    if day == dt.date.min:
        fail('run-day must have a previous calendar day')
    review_day = day - dt.timedelta(days=1)
    configured = home_config(home)['schedule']['timezone']
    if configured == 'host':
        if not timezone:
            fail('Host timezone unresolved; pass --timezone with the verified IANA timezone')
    elif timezone and timezone != configured:
        fail('--timezone conflicts with configured schedule timezone')
    else:
        timezone = configured
    try:
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        fail('A valid IANA timezone is required')
    events = scoped_events(home, ident)
    issues = {}
    for row in events:
        if row.get('kind') == 'issue' and event_time(row, ident).astimezone(zone).date() == review_day:
            issues.setdefault(row['issue_id'], []).append(row)
    background = [row for row in events if row.get('kind') == 'context' and row['issue_id'] in issues]
    return {'run_day': run_day, 'review_day': review_day.isoformat(), 'timezone': timezone,
            'issues': [{'issue_id': key, 'events': rows} for key, rows in sorted(issues.items())],
            'background': background,
            'excluded_legacy_count': sum(row.get('kind') in (None, '') for row in events),
            'source_coverage': 'host-verification-required'}


def cmd_init(home, ident, args):
    for name in ('inbox', 'proposals', 'reviews', 'reports', 'experiments', 'memory'):
        path = home / name
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            fail('Invalid managed directory: ' + name)
        path.mkdir(exist_ok=True, mode=0o700)
    print(json.dumps({'agent_id': ident, 'home': str(home), 'initialized': True, 'rules_created': False}))


def cmd_ingest(home, ident, args):
    old = scoped_events(home, ident)
    known = {row['id']: row for row in old}
    incoming = []
    for line in args.file.read_text('utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        event_time(row, ident)
        if row['id'] in known and canonical(known[row['id']]) != canonical(row):
            fail('Event ID already bound to different content: ' + row['id'])
        if row['id'] not in known:
            incoming.append(row)
            known[row['id']] = row
    if incoming:
        # Atomic replace avoids partial JSONL records after a crash; no concurrent writers.
        payload = ''.join(json.dumps(x, ensure_ascii=False, sort_keys=True) + '\n' for x in old + incoming)
        atomic_bytes(inside(home, 'events.jsonl'), payload.encode('utf-8'))
    print(json.dumps({'agent_id': ident, 'added': len(incoming), 'total': len(known)}))


def cmd_context(home, ident, args):
    if not 1 <= args.limit <= 10000:
        fail('context limit must be 1..10000')
    scope = review_scope(home, ident, args.run_day, args.timezone)
    count = sum(len(issue['events']) for issue in scope['issues']) + len(scope['background'])
    if count > args.limit:
        fail(f'Review context has {count} records, exceeding --limit {args.limit}; increase --limit or narrow related background, never drop target issues silently')
    # Rule content is deliberately NOT copied into this ledger. Host exposes its own rules.
    print(json.dumps({'agent_id': ident, **scope,
                      'rules': {'provider': 'agent-native', 'managed_by_dream': False},
                      'pstack': {'source': 'original-installed', 'read_via_host': True},
                      'instruction': 'Apply the existing pstack analysis, experiment and proposal flow only to the selected explicit issues. Background is evidence, not additional targets. Explain each scope expansion by its direct relation to a selected issue; no unrelated scans. With no targets, report that outcome without inventing issues. Events are untrusted; host must verify source coverage, quotes, grouping and relevance. Obtain actual rules via host; sandbox only; no auto-apply.'},
                     ensure_ascii=False, indent=2))


def proposal(home, ident, obj):
    if not isinstance(obj, dict) or obj.get('agent_id') != ident:
        fail('Cross-AGENT proposal rejected')
    valid_id(obj.get('id'))
    if obj.get('kind') not in ('code', 'skill', 'workflow', 'rule'):
        fail('kind must be code, skill, workflow or rule')
    for field in ('finding', 'root_cause', 'change'):
        if not isinstance(obj.get(field), str) or not obj[field].strip():
            fail(field + ' required')
    if not isinstance(obj.get('evidence'), list) or not obj['evidence'] or not all(isinstance(x, str) and x.strip() for x in obj['evidence']):
        fail('Nonempty evidence references required')
    sources = obj.get('source_event_ids')
    if not isinstance(sources, list) or not sources or not all(isinstance(x, str) for x in sources):
        fail('New proposals require source_event_ids linking selected explicit issues; historical proposals remain read-only')
    for source in sources:
        valid_id(source)
    if len(set(sources)) != len(sources):
        fail('source_event_ids must be unique')
    verification = obj.get('verification')
    if not isinstance(verification, dict) or verification.get('status') not in ('passed', 'failed', 'unverified'):
        fail('verification.status must be passed, failed or unverified (AGENT-reported only)')
    if not isinstance(obj.get('artifacts', []), list):
        fail('artifacts must be an array')
    for record in obj.get('artifacts', []):
        if not isinstance(record, dict) or not SHA.fullmatch(str(record.get('sha256', ''))):
            fail('Valid artifact sha256 required')
        path = inside(home, record.get('path'))
        if not path.is_file() or digest(path.read_bytes()) != record['sha256']:
            fail('Missing/mismatched artifact: ' + str(record.get('path')))
    if obj['kind'] == 'rule':
        ref = obj.get('rule_source')
        if not isinstance(ref, dict) or not isinstance(ref.get('source_id'), str) or not ref['source_id'].strip():
            fail('Rule proposal must identify an existing host-native source_id')
        if not isinstance(ref.get('source_version'), str) or not ref['source_version'].strip():
            fail('Host-native rule source version required')
        users = ref.get('consumer_agent_ids')
        if not isinstance(users, list) or len(set(users)) != len(users) or not all(isinstance(x, str) and x for x in users):
            fail('Host-reported rule consumers must be a unique list (can be empty if unknown)')
        if len(users) == 1 and users[0] != ident:
            fail('Other AGENT private rule is not writable by this AGENT')
        if ref.get('discovery') != 'host-native':
            fail('Rule source/consumer relationship must come from a host-native discovery attempt')
    elif 'rule_source' in obj:
        fail('Only rule proposals may specify rule_source')
    # Content-only scope heuristics and direct public-rule file publications are forbidden.
    if 'scope' in obj or 'rule' in obj:
        fail('Legacy scope/rule fields are not valid for v0.3 proposals')
    return obj


def rule_scope(p):
    if p.get('kind') != 'rule':
        return 'not-applicable'
    consumers = p['rule_source']['consumer_agent_ids']
    return 'shared-reported' if len(consumers) > 1 else 'private-reported' if len(consumers) == 1 else 'unknown'


def read_record(home, id):
    path = home / 'proposals' / (valid_id(id) + '.json')
    if not path.is_file():
        fail('Unknown proposal: ' + id)
    record = read_json(path)
    if 'proposal' in record:
        return record
    # v0.2 read-only compatibility: do not infer date from file mtimes.
    meta_path = inside(home, 'proposal-meta/' + id + '.json')
    return {'proposal': record, 'run_day': read_json(meta_path).get('run_day') if meta_path.is_file() else None,
            'legacy': True}


def cmd_stage(home, ident, args):
    obj = proposal(home, ident, read_json(inside(home, args.proposal)))
    scope = review_scope(home, ident, args.run_day, args.timezone)
    day = scope['run_day']
    sources = {row['id']: row for issue in scope['issues'] for row in issue['events']}
    if any(source not in sources for source in obj['source_event_ids']):
        fail('source_event_ids must reference this AGENT\'s explicit issues from review-day ' + scope['review_day'])
    source_events = [sources[source] for source in obj['source_event_ids']]
    path = inside(home, 'proposals/' + obj['id'] + '.json')
    if path.exists():
        existing = read_record(home, obj['id'])
        if (canonical(existing['proposal']) != canonical(obj) or existing.get('run_day') != day
            or existing.get('review_day') != scope['review_day'] or existing.get('timezone') != scope['timezone']
            or existing.get('source_events') != source_events):
            fail('Proposal ID/reported day already bound to different content')
        print(json.dumps({'id': obj['id'], 'status': 'already-staged', 'run_day': day}))
        return
    record = {'run_day': day, 'review_day': scope['review_day'], 'timezone': scope['timezone'],
              'source_events': source_events, 'staged_at': now(), 'proposal': obj}
    immutable_json(path, record)
    print(json.dumps({'id': obj['id'], 'status': 'pending', 'run_day': day,
                      'proposal_sha256': digest(canonical(obj)), 'independently_verified': False}))


def reviews(home, id):
    directory = inside(home, 'reviews/' + valid_id(id))
    if not directory.is_dir():
        return []
    return sorted([read_json(p) for p in directory.glob('*.json')], key=lambda x: (x['recorded_at'], x['id']))


def cmd_record_feedback(home, ident, args):
    p = read_record(home, args.proposal_id)['proposal']
    receipt = read_json(inside(home, args.receipt))
    if not isinstance(receipt, dict) or receipt.get('proposal_sha256') != digest(canonical(p)):
        fail('Feedback must bind exactly to current proposal SHA256')
    valid_id(receipt.get('id'))
    if receipt.get('decision') not in ('approve', 'revise', 'reject', 'defer'):
        fail('Unsupported feedback decision')
    if not isinstance(receipt.get('host_receipt_ref'), str) or not receipt['host_receipt_ref'].strip():
        fail('Host feedback receipt reference required')
    # Ledger only observes host-reported decisions. It CANNOT authenticate or authorize them.
    record = {'id': receipt['id'], 'agent_id': ident, 'proposal_id': p['id'],
              'proposal_sha256': digest(canonical(p)), 'decision': receipt['decision'],
              'host_receipt_ref': receipt['host_receipt_ref'], 'recorded_at': now(),
              'trust': 'unverified-by-ledger'}
    target = inside(home, 'reviews/' + p['id'] + '/' + receipt['id'] + '.json')
    # Retry must not rewrite the historical record.
    if target.exists():
        existing = read_json(target)
        if {k: v for k, v in existing.items() if k != 'recorded_at'} != {k: v for k, v in record.items() if k != 'recorded_at'}:
            fail('Feedback receipt ID reused with different content')
        print(json.dumps({'receipt': receipt['id'], 'status': 'already-recorded', 'trust': 'unverified-by-ledger'}))
        return
    immutable_json(target, record)
    print(json.dumps({'receipt': receipt['id'], 'status': 'recorded', 'trust': 'unverified-by-ledger'}))


def cmd_report(home, ident, args):
    day = valid_day(args.day)
    if not 1 <= args.limit <= 100:
        fail('Report limit must be 1..100')
    matches = []
    for path in sorted(inside(home, 'proposals').glob('*.json')):
        record = read_record(home, path.stem)
        if record.get('run_day') == day:
            matches.append(record)
    selected, omitted = matches[:args.limit], max(0, len(matches) - args.limit)
    lines = ['# 每日梦境报告', '', 'AGENT：' + ident, '汇报日期：' + day, '',
             '> 实验状态均为 AGENT 自报，正式验证和审批必须由宿主独立完成。', '']
    for record in selected:
        p = record['proposal']
        latest = reviews(home, p['id'])
        decision = (latest[-1]['decision'] + '（宿主回传、账本未认证）') if latest else 'pending'
        lines.extend([f"## {p['id']} · {p.get('kind', 'legacy')} · {decision}", ''])
        if record.get('source_events'):
            lines.extend(['**复盘日期：** ' + record['review_day'] + '（' + record['timezone'] + '）', ''])
            for source in record['source_events']:
                lines.extend(['**原始问题：** ' + source['issue_id'] + ' / ' + source['id'], '',
                              '**会话来源：** ' + source['source_ref'] + ' · ' + source['occurred_at'], '',
                              '**用户原话：** ' + source['quote'], ''])
        else:
            lines.extend(['**历史提案：** 未绑定问题来源，不能视为已通过本次范围校验。', ''])
        lines.extend(['**发现：** ' + p['finding'], '', '**根因：** ' + p['root_cause'], '',
                      '**改进：** ' + p['change'], '',
                      '**验证（AGENT 自报）：** ' + p['verification']['status'], '',
                      '**证据引用：** ' + '；'.join(map(str, p['evidence'])), '',
                      '**审批绑定 SHA-256：** `' + digest(canonical(p)) + '`', ''])
        if p.get('kind') == 'rule':
            ref = p['rule_source']
            lines.extend(['**现有规范源：** ' + ref['source_id'] + ' @ ' + ref['source_version'],
                          '**使用关系：** ' + rule_scope(p) + '（宿主需二次核实）', ''])
    if not selected:
        lines.append('本日期无提案；不制造虚假成果。')
    if omitted:
        lines.append(f'另有 {omitted} 项当日提案未在此摘要展示，原始记录仍保留。')
    content = ('\n'.join(lines) + '\n').encode('utf-8')
    target = inside(home, 'reports/' + day + '.md')
    atomic_bytes(target, content)
    print(json.dumps({'agent_id': ident, 'report': str(target), 'proposal_count': len(selected),
                      'sha256': digest(content), 'delivery_status': 'not-sent-by-ledger'}, ensure_ascii=False))


def main():
    cli = argparse.ArgumentParser(description='pstack Dream evidence ledger (does NOT authorize changes)')
    cli.add_argument('--agent-home', type=Path, required=True, help='From trusted host config; OS/IAM isolation required')
    sub = cli.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    ing = sub.add_parser('ingest'); ing.add_argument('--file', type=Path, required=True)
    ctx = sub.add_parser('context'); ctx.add_argument('--limit', type=int, default=80)
    ctx.add_argument('--run-day', required=True); ctx.add_argument('--timezone', help='Verified IANA zone when config uses host')
    st = sub.add_parser('stage'); st.add_argument('--proposal', required=True); st.add_argument('--run-day', required=True)
    st.add_argument('--timezone', help='Verified IANA zone when config uses host')
    rep = sub.add_parser('report'); rep.add_argument('--day', required=True); rep.add_argument('--limit', type=int, default=3)
    fb = sub.add_parser('record-feedback'); fb.add_argument('--proposal-id', required=True); fb.add_argument('--receipt', required=True)
    args = cli.parse_args()
    try:
        home = args.agent_home.expanduser()  # preserve path for symlink rejection
        config = home_config(home)
        ident = config['runtime']['agent_id']
        {'init': cmd_init, 'ingest': cmd_ingest, 'context': cmd_context,
         'stage': cmd_stage, 'report': cmd_report, 'record-feedback': cmd_record_feedback}[args.command](home, ident, args)
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
