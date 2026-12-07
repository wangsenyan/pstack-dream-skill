#!/usr/bin/env python3
"""Initialize Dream private state from one config template; no rule/scheduler ownership."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dream'))
from channels import atomic_json, bind, month_for
from install import tree_identical

ID = re.compile(r'^[a-z][a-z0-9_-]{0,63}$')


def main():
    cli = argparse.ArgumentParser(description='Provision per-AGENT Dream state; no host capability is simulated')
    cli.add_argument('--host-id', default=os.environ.get('PSTACK_HOST_ID'))
    cli.add_argument('--instance-id', default=os.environ.get('PSTACK_INSTANCE_ID'))
    cli.add_argument('--current-session', default=os.environ.get('PSTACK_ACTIVE_SESSION_ID'))
    cli.add_argument('--timezone', default=os.environ.get('PSTACK_TIMEZONE', 'host'))
    cli.add_argument('--month', help='Verified host-local YYYY-MM')
    cli.add_argument('--data-root', type=Path)
    cli.add_argument('--skills-dir', type=Path)
    args = cli.parse_args()
    try:
        if not args.host_id or not ID.fullmatch(args.host_id):
            raise ValueError('Trusted host-id required: lowercase letters/digits/_/-')
        if args.instance_id and not ID.fullmatch(args.instance_id):
            raise ValueError('Invalid instance-id')
        if args.timezone != 'host':
            try:
                ZoneInfo(args.timezone)
            except ZoneInfoNotFoundError:
                raise ValueError('Invalid IANA timezone') from None
        root = Path(__file__).resolve().parents[1]
        defaults = json.loads((root / 'config/defaults.json').read_text('utf-8'))
        data_root = (args.data_root or Path(defaults['runtime']['data_root'])).expanduser().resolve()
        skills_dir = (args.skills_dir or Path(defaults['install']['skills_dir'])).expanduser().resolve()
        installed = skills_dir / 'dream-engine'
        if (installed.is_symlink() or not (installed / 'SKILL.md').is_file()
            or 'version: 0.3.0' not in (installed / 'SKILL.md').read_text('utf-8')
            or not tree_identical(root / 'dream', installed)):
            raise ValueError('Dream Engine v0.3.0 not byte-compatible with bundle; review instead of overwriting')
        home = data_root / args.host_id
        if args.instance_id:
            home = home / 'instances' / args.instance_id
        agent_id = args.host_id if not args.instance_id else args.host_id + '--' + args.instance_id
        if len(agent_id) > 64:
            raise ValueError('Combined AGENT ID must be 64 characters or fewer')
        if home.is_symlink() or data_root.is_symlink():
            raise ValueError('Symlinked AGENT runtime not supported')
        home.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(home, 0o700)
        cfg_path = home / 'config.json'
        if cfg_path.exists():
            cfg = json.loads(cfg_path.read_text('utf-8'))
            if (cfg.get('schema_version') != 2 or cfg.get('runtime', {}).get('agent_id') != agent_id
                or Path(cfg['runtime']['agent_home']).expanduser().resolve() != home
                or Path(cfg['runtime']['data_root']).expanduser().resolve() != data_root):
                raise ValueError('Existing config incompatible: preserve and review upgrade, no overwrite')
            if ('report_at' in cfg.get('schedule', {})
                or cfg.get('schedule', {}).get('report_trigger') != 'after-reflection'):
                raise ValueError('Legacy schedule: migrate to one native job and report_trigger=after-reflection per README section 1.5; config preserved')
            status = 'reused'
        else:
            cfg = defaults
            cfg['runtime'].update({'data_root': str(data_root), 'host_id': args.host_id,
                                   'instance_id': args.instance_id, 'agent_id': agent_id,
                                   'agent_home': str(home)})
            cfg['install']['skills_dir'] = str(skills_dir)
            cfg['schedule']['timezone'] = args.timezone
            atomic_json(cfg_path, cfg)
            status = 'created'
        cmd = [sys.executable, str(root / 'dream/dream.py'), '--agent-home', str(home), 'init']
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        channel = {'status': 'unbound'}
        if args.current_session:
            month = args.month or month_for(cfg['schedule']['timezone'])
            channel = bind(home, month, args.current_session, 'active')
        print(json.dumps({'agent_id': agent_id, 'config': str(cfg_path), 'status': status,
                          'channel': channel, 'rules_created': False,
                          'scheduler': {'provider': 'host-native', 'registered': False,
                                        'dream_at': cfg['schedule']['dream_at'],
                                        'report_trigger': cfg['schedule']['report_trigger'],
                                        'timezone': cfg['schedule']['timezone']},
                          'activation': 'PARTIAL',
                          'required_host_checks': ['single native schedule ID and reflection-to-delivery verification',
                                                   'native rule source discovery',
                                                   'previous-day explicit issue sources, coverage and isolation',
                                                   'pstack invocation in native sandbox',
                                                   'session delivery with verified session ID',
                                                   'authenticated human approval and apply gate']},
                         ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(json.dumps({'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
