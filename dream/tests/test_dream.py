import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / 'dream/dream.py'
DEFAULTS = ROOT / 'config/defaults.json'


class DreamLedgerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.homes = {}
        for agent in ('codex', 'workbuddy'):
            home = self.base / agent
            home.mkdir()
            config = json.loads(DEFAULTS.read_text('utf8'))
            config['runtime'].update({'host_id': agent, 'agent_id': agent, 'agent_home': str(home),
                                      'data_root': str(self.base)})
            config['schedule']['timezone'] = 'Asia/Shanghai'
            (home / 'config.json').write_text(json.dumps(config))
            self.homes[agent] = home
            self.cli(agent, 'init')

    def cli(self, agent, *args, fails=False, auto_day=True):
        if auto_day and args[0] in ('context', 'stage') and '--run-day' not in args:
            args = (*args, '--run-day', '2026-12-07')
        cp = subprocess.run([sys.executable, str(CLI), '--agent-home', str(self.homes[agent]),
                             *[str(x) for x in args]], capture_output=True, text=True)
        if fails:
            self.assertNotEqual(cp.returncode, 0, cp.stdout)
        else:
            self.assertEqual(cp.returncode, 0, cp.stderr)
        return cp

    def event(self, id='issue1', kind='issue', **fields):
        obj = {'id': id, 'agent_id': 'codex', 'kind': kind, 'issue_id': 'scope1',
               'occurred_at': '2026-12-06T10:00:00+08:00', 'source_ref': 'host://session1/' + id,
               'role': 'user' if kind == 'issue' else 'assistant', 'summary': 'Review stayed too broad'}
        obj['quote' if kind == 'issue' else 'relation'] = (
            'Please focus on the explicit problem' if kind == 'issue' else 'Shows the response to this problem')
        obj.update(fields)
        return obj

    def ingest(self, *events, agent='codex', fails=False):
        src = self.base / 'input.jsonl'
        src.write_text(''.join(json.dumps(event) + '\n' for event in events), encoding='utf-8')
        return self.cli(agent, 'ingest', '--file', src, fails=fails)

    def make_proposal(self, id='p1', kind='code', verified='passed', **fields):
        self.ingest(self.event())
        obj = {'id': id, 'agent_id': 'codex', 'kind': kind,
               'finding': 'Old UI control remains', 'root_cause': 'No removal regression',
               'change': 'Add a focused regression assertion',
               'evidence': ['host-task:case-1'],
               'source_event_ids': ['issue1'],
               'verification': {'status': verified, 'checks': [{'command': 'fake-command', 'exit_code': 0}]},
               'artifacts': []}
        obj.update(fields)
        src = self.homes['codex'] / 'inbox' / f'{id}.json'
        src.write_text(json.dumps(obj, ensure_ascii=False))
        return obj

    def test_no_rule_store_is_created(self):
        for home in self.homes.values():
            self.assertFalse((home / 'rules.md').exists())
        self.assertFalse((self.base / '_shared').exists())
        self.assertNotIn('shared_rules', self.cli('codex', 'context').stdout)
        self.assertIn('agent-native', self.cli('codex', 'context').stdout)

    def test_events_isolated_and_all_or_nothing(self):
        src = self.base / 'events.jsonl'
        event = {'id': 'event1', 'agent_id': 'codex', 'summary': 'only codex history'}
        src.write_text(json.dumps(event) + '\n')
        self.cli('codex', 'ingest', '--file', src)
        self.cli('codex', 'ingest', '--file', src)
        self.assertEqual(len((self.homes['codex'] / 'events.jsonl').read_text().splitlines()), 1)
        self.assertNotIn('only codex', self.cli('workbuddy', 'context').stdout)
        self.cli('workbuddy', 'ingest', '--file', src, fails=True)
        bad = dict(event, id='event2', agent_id='workbuddy')
        src.write_text(json.dumps(dict(event, id='event3')) + '\n' + json.dumps(bad) + '\n')
        self.cli('codex', 'ingest', '--file', src, fails=True)
        self.assertEqual(len((self.homes['codex'] / 'events.jsonl').read_text().splitlines()), 1)

    def test_staging_atomic_idempotent_date_and_report_hash(self):
        obj = self.make_proposal()
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', '--run-day', '2026-12-07')
        self.assertFalse((self.homes['codex'] / 'proposal-meta').exists())
        record = json.loads((self.homes['codex'] / 'proposals/p1.json').read_text())
        self.assertEqual(record['run_day'], '2026-12-07')
        self.assertEqual(record['review_day'], '2026-12-06')
        self.assertEqual(record['timezone'], 'Asia/Shanghai')
        self.assertEqual(record['proposal'], obj)
        self.assertIn('already-staged', self.cli('codex', 'stage', '--proposal',
                                                'inbox/p1.json', '--run-day', '2026-12-07').stdout)
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', '--run-day', '2026-12-08', fails=True)
        self.cli('codex', 'report', '--day', '2026-12-07')
        report = self.homes['codex'] / 'reports/2026-12-07.md'
        first = report.read_bytes()
        self.assertIn('AGENT 自报', first.decode())
        self.assertIn('2026-12-06', first.decode())
        self.assertIn('host://session1/issue1', first.decode())
        self.assertIn('Please focus on the explicit problem', first.decode())
        self.cli('codex', 'report', '--day', '2026-12-07')
        self.assertEqual(first, report.read_bytes(), 'Retry must not change delivery digest')
        self.cli('codex', 'report', '--day', '2026-12-08')
        self.assertNotIn('Old UI control', (self.homes['codex'] / 'reports/2026-12-08.md').read_text())

    def test_fake_verification_does_not_grant_authorization(self):
        self.make_proposal(verified='passed')
        output = self.cli('codex', 'stage', '--proposal', 'inbox/p1.json').stdout
        self.assertFalse(json.loads(output)['independently_verified'])
        for forbidden in ('authorize', 'apply', 'publish-rule', 'decide'):
            self.cli('codex', forbidden, fails=True)
        self.assertFalse((self.homes['codex'] / 'decisions').exists())

    def test_artifact_path_and_hash_check(self):
        artifact = self.homes['codex'] / 'inbox/patch.diff'
        artifact.write_bytes(b'patch-1')
        sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
        self.make_proposal(artifacts=[{'path': 'inbox/patch.diff', 'sha256': sha}])
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json')
        artifact.write_bytes(b'tampered')
        self.make_proposal(id='p2', artifacts=[{'path': 'inbox/patch.diff', 'sha256': sha}])
        self.cli('codex', 'stage', '--proposal', 'inbox/p2.json', fails=True)
        self.make_proposal(id='p3', artifacts=[{'path': '../workbuddy/config.json', 'sha256': sha}])
        self.cli('codex', 'stage', '--proposal', 'inbox/p3.json', fails=True)
        self.cli('codex', 'stage', '--proposal', '../workbuddy/config.json', fails=True)

    def test_rule_scope_derived_from_same_source_consumers(self):
        def rule(id, users):
            return self.make_proposal(id=id, kind='rule', rule_source={
                'source_id': 'native://rules/replacements', 'source_version': 'sha256:abc123',
                'consumer_agent_ids': users, 'discovery': 'host-native'})
        for id, users, expected in [('a', ['codex'], 'private-reported'),
                                    ('b', ['codex', 'workbuddy'], 'shared-reported'),
                                    ('c', [], 'unknown')]:
            rule(id, users)
            self.cli('codex', 'stage', '--proposal', f'inbox/{id}.json', '--run-day', '2026-12-07')
        self.cli('codex', 'report', '--day', '2026-12-07')
        report = (self.homes['codex'] / 'reports/2026-12-07.md').read_text()
        for expected in ('private-reported', 'shared-reported', 'unknown'):
            self.assertIn(expected, report)
        self.assertFalse((self.base / '_shared').exists())
        self.assertFalse((self.homes['codex'] / 'rules.md').exists())
        rule('d', ['workbuddy'])
        self.cli('codex', 'stage', '--proposal', 'inbox/d.json', fails=True)
        rule('e', ['codex', 'codex'])
        self.cli('codex', 'stage', '--proposal', 'inbox/e.json', fails=True)

    def test_legacy_scope_field_rejected_from_new_proposal(self):
        self.make_proposal(scope='shared')
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', fails=True)

    def test_append_only_feedback_is_audit_not_authorization(self):
        obj = self.make_proposal(verified='unverified')
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', '--run-day', '2026-12-07')
        sha = hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                         separators=(',', ':')).encode()).hexdigest()
        for refid, choice in [('receipt1', 'approve'), ('receipt2', 'reject')]:
            path = self.homes['codex'] / 'inbox' / f'{refid}.json'
            path.write_text(json.dumps({'id': refid, 'decision': choice,
                                        'proposal_sha256': sha, 'host_receipt_ref': refid}))
            self.cli('codex', 'record-feedback', '--proposal-id', 'p1',
                     '--receipt', f'inbox/{refid}.json')
        self.assertEqual(len(list((self.homes['codex'] / 'reviews/p1').glob('*.json'))), 2)
        self.assertIn('already-recorded', self.cli('codex', 'record-feedback', '--proposal-id', 'p1',
                                                  '--receipt', 'inbox/receipt2.json').stdout)
        self.cli('codex', 'report', '--day', '2026-12-07')
        report = (self.homes['codex'] / 'reports/2026-12-07.md').read_text()
        self.assertIn('reject（宿主回传、账本未认证）', report)
        self.assertNotIn('authorized', self.cli('codex', 'context').stdout)
        self.cli('codex', 'authorize', '--proposal-id', 'p1', fails=True)

    def test_legacy_read_does_not_invent_report_day(self):
        obj = self.make_proposal()
        del obj['source_event_ids']
        (self.homes['codex'] / 'proposals/legacy.json').write_text(json.dumps(dict(obj, id='legacy')))
        self.cli('codex', 'report', '--day', '2026-12-07')
        self.assertNotIn('Old UI control', (self.homes['codex'] / 'reports/2026-12-07.md').read_text())
        (self.homes['codex'] / 'proposal-meta').mkdir()
        (self.homes['codex'] / 'proposal-meta/legacy.json').write_text('{"run_day":"2026-12-07"}')
        self.cli('codex', 'report', '--day', '2026-12-07')
        report = (self.homes['codex'] / 'reports/2026-12-07.md').read_text()
        self.assertIn('Old UI control', report)
        self.assertIn('未绑定问题来源', report)

    def test_context_selects_yesterday_issues_and_groups_repeated_feedback(self):
        self.ingest(
            self.event('before', occurred_at='2026-12-05T15:59:59Z', issue_id='old'),
            self.event('start', occurred_at='2026-12-05T16:00:00Z'),
            self.event('end', occurred_at='2026-12-06T15:59:59Z'),
            self.event('after', occurred_at='2026-12-06T16:00:00Z', issue_id='today'),
            self.event('background', kind='context', occurred_at='2026-12-05T09:00:00+08:00'),
            self.event('unrelated', kind='context', issue_id='other'),
            {'id': 'routine', 'agent_id': 'codex', 'summary': 'Routine successful command'})
        result = json.loads(self.cli('codex', 'context').stdout)
        self.assertEqual(result['review_day'], '2026-12-06')
        self.assertEqual(len(result['issues']), 1)
        self.assertEqual(result['issues'][0]['issue_id'], 'scope1')
        self.assertEqual([event['id'] for event in result['issues'][0]['events']], ['start', 'end'])
        self.assertEqual([event['id'] for event in result['background']], ['background'])
        self.assertEqual(result['excluded_legacy_count'], 1)
        self.assertEqual(result['source_coverage'], 'host-verification-required')

    def test_empty_scope_does_not_promote_background_or_legacy_events(self):
        self.ingest(self.event('old', occurred_at='2026-12-05T10:00:00+08:00'),
                    self.event('background', kind='context'),
                    {'id': 'legacy', 'agent_id': 'codex', 'summary': 'Something might be wrong'})
        result = json.loads(self.cli('codex', 'context').stdout)
        self.assertEqual(result['issues'], [])
        self.assertEqual(result['background'], [])
        self.assertEqual(result['excluded_legacy_count'], 1)
        self.cli('codex', 'report', '--day', '2026-12-07')
        report = (self.homes['codex'] / 'reports/2026-12-07.md').read_text()
        self.assertIn('本日期无提案', report)

    def test_scope_handles_calendar_boundaries_and_dst(self):
        self.ingest(self.event('leap', occurred_at='2024-02-29T23:59:59+08:00'),
                    self.event('year', occurred_at='2026-12-31T23:59:59+08:00'))
        for run_day, expected_day, expected_id in [('2024-03-01', '2024-02-29', 'leap'),
                                                   ('2027-01-01', '2026-12-31', 'year')]:
            with self.subTest(run_day=run_day):
                result = json.loads(self.cli('codex', 'context', '--run-day', run_day).stdout)
                self.assertEqual(result['review_day'], expected_day)
                self.assertEqual(result['issues'][0]['events'][0]['id'], expected_id)
        path = self.homes['codex'] / 'config.json'
        cfg = json.loads(path.read_text())
        cfg['schedule']['timezone'] = 'America/New_York'
        path.write_text(json.dumps(cfg))
        self.ingest(self.event('fall1', occurred_at='2026-11-01T01:30:00-04:00'),
                    self.event('fall2', occurred_at='2026-11-01T01:30:00-05:00'),
                    self.event('nextday', occurred_at='2026-11-02T00:00:00-05:00'))
        result = json.loads(self.cli('codex', 'context', '--run-day', '2026-11-02').stdout)
        self.assertEqual([e['id'] for e in result['issues'][0]['events']], ['fall1', 'fall2'])

    def test_scope_requires_fixed_run_day_and_verified_timezone(self):
        result = self.cli('codex', 'context', fails=True, auto_day=False)
        self.assertIn('--run-day', result.stderr)
        self.make_proposal()
        result = self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', fails=True, auto_day=False)
        self.assertIn('--run-day', result.stderr)
        self.cli('codex', 'context', '--timezone', 'UTC', fails=True)
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', '--timezone', 'UTC', fails=True)
        path = self.homes['codex'] / 'config.json'
        cfg = json.loads(path.read_text())
        cfg['schedule']['timezone'] = 'host'
        path.write_text(json.dumps(cfg))
        self.cli('codex', 'context', fails=True)
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', fails=True)
        self.cli('codex', 'context', '--timezone', 'Invalid/Timezone', fails=True)
        result = json.loads(self.cli('codex', 'context', '--timezone', 'Asia/Shanghai').stdout)
        self.assertEqual(result['timezone'], 'Asia/Shanghai')
        self.assertEqual(result['review_day'], '2026-12-06')
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', '--timezone', 'Asia/Shanghai')
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', '--timezone', 'Asia/Hong_Kong', fails=True)

    def test_context_limit_never_silently_drops_target_issues(self):
        self.ingest(self.event('one'), self.event('two', issue_id='scope2'))
        result = self.cli('codex', 'context', '--limit', '1', fails=True)
        self.assertIn('2 records', result.stderr)
        self.assertEqual(result.stdout, '')
        result = json.loads(self.cli('codex', 'context', '--limit', '2').stdout)
        self.assertEqual(len(result['issues']), 2)

    def test_invalid_structured_events_do_not_partially_ingest(self):
        self.ingest(self.event())
        path = self.homes['codex'] / 'events.jsonl'
        before = path.read_bytes()
        for fields in ({'source_ref': ''}, {'role': 'assistant'}, {'quote': ''},
                       {'occurred_at': '2026-12-06T10:00:00'}, {'occurred_at': 'yesterday'},
                       {'issue_id': ''}, {'kind': 'anything'}, {'role': 'system'},
                       {'kind': 'context', 'relation': ''}):
            with self.subTest(fields=fields):
                self.ingest(self.event('valid-new'), self.event('invalid', **fields), fails=True)
                self.assertEqual(path.read_bytes(), before)

    def test_event_id_conflict_is_atomic_and_identical_retry_is_idempotent(self):
        event = self.event()
        self.ingest(event)
        path = self.homes['codex'] / 'events.jsonl'
        before = path.read_bytes()
        self.ingest(event, event)
        self.assertEqual(path.read_bytes(), before)
        self.ingest(self.event('new'), dict(event, quote='Changed quote'), fails=True)
        self.assertEqual(path.read_bytes(), before)
        self.ingest(self.event('new'), self.event('new', quote='Different same-batch quote'), fails=True)
        self.assertEqual(path.read_bytes(), before)

    def test_stage_rejects_unselected_sources(self):
        self.ingest(self.event('old', occurred_at='2026-12-05T10:00:00+08:00'),
                    self.event('background', kind='context'))
        self.ingest(self.event('foreign', agent_id='workbuddy'), agent='workbuddy')
        for sources in ([], ['missing'], ['old'], ['background'], ['foreign'], ['issue1', 'issue1']):
            with self.subTest(sources=sources):
                self.make_proposal(source_event_ids=sources)
                self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', fails=True)
                self.assertFalse((self.homes['codex'] / 'proposals/p1.json').exists())
        obj = self.make_proposal()
        del obj['source_event_ids']
        (self.homes['codex'] / 'inbox/p1.json').write_text(json.dumps(obj))
        result = self.cli('codex', 'stage', '--proposal', 'inbox/p1.json', fails=True)
        self.assertIn('source_event_ids', result.stderr)

    def test_multiple_feedback_sources_are_preserved_in_stable_report(self):
        self.ingest(self.event('issue2', quote='The same issue happened again'))
        self.make_proposal(source_event_ids=['issue1', 'issue2'])
        self.cli('codex', 'stage', '--proposal', 'inbox/p1.json')
        self.cli('codex', 'report', '--day', '2026-12-07')
        report = self.homes['codex'] / 'reports/2026-12-07.md'
        first = report.read_bytes()
        self.assertIn('host://session1/issue1', first.decode())
        self.assertIn('host://session1/issue2', first.decode())
        self.assertIn('The same issue happened again', first.decode())
        self.ingest(self.event('unrelated', issue_id='other'))
        self.cli('codex', 'report', '--day', '2026-12-07')
        self.assertEqual(report.read_bytes(), first)

    def test_reading_tampered_event_records_fails_before_review(self):
        event = self.event()
        event['role'] = 'assistant'
        (self.homes['codex'] / 'events.jsonl').write_text(json.dumps(event) + '\n')
        self.cli('codex', 'context', fails=True)

    def test_agent_home_symlink_is_rejected(self):
        alias = self.base / 'alias'
        alias.symlink_to(self.homes['codex'], target_is_directory=True)
        proc = subprocess.run([sys.executable, str(CLI), '--agent-home', str(alias), 'context',
                               '--run-day', '2026-12-07'],
                              capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('AGENT home must be an existing directory', proc.stderr)


if __name__ == '__main__':
    unittest.main()
