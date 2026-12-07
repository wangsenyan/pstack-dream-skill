import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
INSTALL = ROOT / 'scripts/install.py'
SETUP = ROOT / 'scripts/setup.py'
CHANNELS = ROOT / 'scripts/channels.py'


class SetupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.skills = cls.base / 'skills'
        cls.data = cls.base / 'data'
        cp = cls.call(INSTALL, '--skills-dir', cls.skills)
        if cp.returncode:
            raise AssertionError(cp.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @staticmethod
    def call(script, *args):
        return subprocess.run([sys.executable, str(script), *[str(a) for a in args]],
                              capture_output=True, text=True)

    def setup_host(self, host, session=None, instance=None):
        args = ['--host-id', host, '--data-root', self.data, '--skills-dir', self.skills,
                '--timezone', 'Asia/Shanghai', '--month', '2026-12']
        if session:
            args += ['--current-session', session]
        if instance:
            args += ['--instance-id', instance]
        result = self.call(SETUP, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_installer_links_original_docs_and_all_skills(self):
        self.assertEqual(len(list((self.skills / '.pstack-upstream/skills').glob('*/SKILL.md'))), 60)
        poteto = self.skills / 'poteto-help'
        self.assertTrue(poteto.is_symlink())
        self.assertTrue(((poteto / 'SKILL.md').resolve().parent / '../../README.md').resolve().is_file())
        self.assertTrue(((poteto / 'SKILL.md').resolve().parent / '../../docs/guide/01-setup.md').resolve().is_file())
        plan = self.call(INSTALL, '--skills-dir', self.skills, '--plan')
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertEqual(plan.stdout.count('REUSE_LINK'), 60)
        self.assertIn('REUSE_DREAM_EXACT', plan.stdout)
        second = self.call(INSTALL, '--skills-dir', self.skills)
        self.assertEqual(second.returncode, 0, second.stderr)

    def test_reuses_existing_nonidentical_without_overwrite(self):
        alt = self.base / 'custom'
        alt.mkdir(exist_ok=True)
        src = self.skills / 'architect/SKILL.md'
        custom = alt / 'architect'
        custom.mkdir(exist_ok=True)
        original = src.read_text()
        (custom / 'SKILL.md').write_text(original + '\n# project customization\n')
        before = (custom / 'SKILL.md').read_bytes()
        cp = self.call(INSTALL, '--skills-dir', alt)
        self.assertEqual(cp.returncode, 3, cp.stderr)
        self.assertIn('REUSE_UNVERIFIED', cp.stdout)
        self.assertEqual((custom / 'SKILL.md').read_bytes(), before)
        self.assertTrue((alt / '.pstack-upstream').is_dir())

    def test_existing_flat_skill_not_overwritten_and_needs_reference_check(self):
        alt = self.base / 'flat'
        skill = alt / 'architect'
        skill.mkdir(parents=True, exist_ok=True)
        original = (self.skills / '.pstack-upstream/skills/architect/SKILL.md').read_bytes()
        (skill / 'SKILL.md').write_bytes(original)
        cp = self.call(INSTALL, '--skills-dir', alt)
        self.assertEqual(cp.returncode, 3, cp.stderr)
        self.assertIn('REUSE_FLAT_NEEDS_REFERENCE_CHECK', cp.stdout)
        self.assertEqual((skill / 'SKILL.md').read_bytes(), original)

    def test_old_dream_engine_blocks_install_without_deletion(self):
        alt = self.base / 'old'
        old = alt / 'dream-engine'
        old.mkdir(parents=True, exist_ok=True)
        old_md = '---\nname: dream-engine\nversion: 0.2.0\n---\n'
        (old / 'SKILL.md').write_text(old_md)
        cp = self.call(INSTALL, '--skills-dir', alt)
        self.assertEqual(cp.returncode, 2)
        self.assertIn('CONFLICT_DREAM_VERSION', cp.stdout)
        self.assertFalse((alt / '.pstack-upstream').exists())
        self.assertEqual((old / 'SKILL.md').read_text(), old_md)

    def test_fresh_setup_never_creates_rules_and_is_idempotent(self):
        first = self.setup_host('codex', 'session-dec')
        self.assertEqual(first['activation'], 'PARTIAL')
        self.assertEqual(first['scheduler']['dream_at'], '05:00')
        self.assertEqual(first['scheduler']['report_trigger'], 'after-reflection')
        self.assertNotIn('report_at', first['scheduler'])
        second = self.setup_host('codex', 'session-dec')
        self.assertEqual(second['status'], 'reused')
        home = self.data / 'codex'
        self.assertFalse((home / 'rules.md').exists())
        self.assertFalse((self.data / '_shared').exists())
        self.assertFalse((home / 'proposal-meta').exists())
        cfg = json.loads((home / 'config.json').read_text())
        self.assertEqual(cfg['schema_version'], 2)
        self.assertEqual(cfg['rules']['provider'], 'agent-native')
        self.assertEqual(json.loads((home / 'channels.json').read_text())['months']['2026-12']['session_id'], 'session-dec')

    def test_multi_instance_and_host_isolation(self):
        self.setup_host('codex', 'agent-a-dec', 'a')
        self.setup_host('codex', 'agent-b-dec', 'b')
        self.setup_host('workbuddy', 'workbuddy-dec')
        a = self.data / 'codex/instances/a'
        b = self.data / 'codex/instances/b'
        self.assertNotEqual(json.loads((a / 'config.json').read_text())['runtime']['agent_id'],
                            json.loads((b / 'config.json').read_text())['runtime']['agent_id'])
        self.assertNotEqual(json.loads((a / 'channels.json').read_text())['months']['2026-12']['session_id'],
                            json.loads((b / 'channels.json').read_text())['months']['2026-12']['session_id'])
        self.assertFalse((self.data / '_shared').exists())

    def test_monthly_channels_deduplicate_and_recover_lock(self):
        self.setup_host('zcode', 'zcode-dec')
        home = self.data / 'zcode'
        resolve = self.call(CHANNELS, '--agent-home', home, 'resolve', '--month', '2026-12')
        self.assertEqual(json.loads(resolve.stdout)['status'], 'bound')
        next_month = self.call(CHANNELS, '--agent-home', home, 'resolve', '--month', '2027-01')
        self.assertEqual(json.loads(next_month.stdout)['status'], 'requires-host-session')
        bind = self.call(CHANNELS, '--agent-home', home, 'bind', '--month', '2027-01',
                         '--source', 'host-created', '--session-id', 'zcode-jan')
        self.assertEqual(bind.returncode, 0, bind.stderr)
        same = self.call(CHANNELS, '--agent-home', home, 'bind', '--month', '2027-01',
                         '--source', 'host-created', '--session-id', 'zcode-jan')
        self.assertIn('reused', same.stdout)
        change = self.call(CHANNELS, '--agent-home', home, 'bind', '--month', '2027-01',
                           '--source', 'host-created', '--session-id', 'hijack')
        self.assertNotEqual(change.returncode, 0)
        old = self.call(CHANNELS, '--agent-home', home, 'bind', '--month', '2027-02',
                        '--source', 'host-created', '--session-id', 'zcode-dec')
        self.assertNotEqual(old.returncode, 0)
        self.assertTrue((home / '.channels.lock').is_file(), 'File lock persists but OS releases on process exit')
        self.assertEqual(self.call(CHANNELS, '--agent-home', home, 'resolve', '--month', '2027-01').returncode, 0)

    def test_setup_blocks_old_config_without_changing_it(self):
        home = self.data / 'doubao'
        home.mkdir(parents=True, exist_ok=True)
        original = '{"schema_version": 1, "runtime": {"host_id":"doubao"}}'
        (home / 'config.json').write_text(original)
        cp = self.call(SETUP, '--host-id', 'doubao', '--data-root', self.data, '--skills-dir', self.skills)
        self.assertNotEqual(cp.returncode, 0)
        self.assertEqual((home / 'config.json').read_text(), original)

    def test_legacy_schedule_requires_migration_without_overwrite(self):
        self.setup_host('legacy-schedule')
        home = self.data / 'legacy-schedule'
        path = home / 'config.json'
        cfg = json.loads(path.read_text())
        del cfg['schedule']['report_trigger']
        cfg['schedule']['report_at'] = '07:00'
        cfg['schedule']['dream_at'] = '02:30'
        path.write_text(json.dumps(cfg))
        before = path.read_bytes()
        result = self.call(SETUP, '--host-id', 'legacy-schedule',
                           '--data-root', self.data, '--skills-dir', self.skills)
        self.assertEqual(result.returncode, 2)
        self.assertIn('Legacy schedule', result.stderr)
        self.assertEqual(path.read_bytes(), before)
        del cfg['schedule']['report_at']
        cfg['schedule']['report_trigger'] = 'after-reflection'
        path.write_text(json.dumps(cfg))
        migrated = self.setup_host('legacy-schedule')
        self.assertEqual(migrated['scheduler']['dream_at'], '02:30')
        self.assertEqual(migrated['scheduler']['report_trigger'], 'after-reflection')

    def test_unbound_session_is_not_faked(self):
        status = self.setup_host('doubao2')
        self.assertEqual(status['channel']['status'], 'unbound')
        self.assertFalse((self.data / 'doubao2/channels.json').exists())
        pending = self.call(CHANNELS, '--agent-home', self.data / 'doubao2', 'resolve', '--month', '2026-12')
        self.assertEqual(json.loads(pending.stdout)['status'], 'requires-host-session')


if __name__ == '__main__':
    unittest.main()
