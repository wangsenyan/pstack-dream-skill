#!/usr/bin/env python3
"""Per-AGENT monthly session registry; trusted session creation/delivery is host-owned."""
import argparse
from contextlib import contextmanager
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MONTH = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')


def month_for(timezone):
    if timezone == 'host':
        return dt.datetime.now().astimezone().strftime('%Y-%m')
    try:
        return dt.datetime.now(ZoneInfo(timezone)).strftime('%Y-%m')
    except ZoneInfoNotFoundError:
        raise ValueError('Invalid IANA timezone: ' + timezone) from None


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(path.name + '.tmp-' + str(os.getpid()))
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as fd:
        json.dump(value, fd, indent=2, ensure_ascii=False)
        fd.write('\n')
        fd.flush()
        os.fsync(fd.fileno())
    os.replace(tmp, path)


def config_for(home):
    if home.is_symlink() or not home.is_dir():
        raise ValueError('AGENT home must be an existing real directory')
    config = json.loads((home / 'config.json').read_text('utf-8'))
    if config.get('schema_version') != 2 or Path(config['runtime']['agent_home']).resolve() != home.resolve():
        raise ValueError('AGENT home and v0.3 config do not match')
    if config['channel']['mode'] != 'monthly':
        raise ValueError('Only monthly channel mode supported')
    return config


def load_registry(home, agent_id):
    path = home / 'channels.json'
    if not path.exists():
        return {'schema_version': 2, 'agent_id': agent_id, 'months': {}}
    registry = json.loads(path.read_text('utf-8'))
    if registry.get('agent_id') != agent_id:
        if registry.get('schema_version') == 1 and registry.get('host_id') == agent_id:
            # Read-only v0.2 compatibility; next successful bind writes schema v2.
            return {'schema_version': 2, 'agent_id': agent_id, 'months': registry['months']}
        raise ValueError('Cross-AGENT channel registry rejected')
    return registry


@contextmanager
def host_lock(home):
    """OS-released lock: crashes do not strand a lock directory. Unix and Windows."""
    file = home / '.channels.lock'
    if file.is_symlink() or file.is_dir():
        raise ValueError('Legacy lock directory: confirm old writer stopped before manual cleanup')
    with open(file, 'a+b') as stream:
        if os.name == 'nt':
            import msvcrt
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b'0')
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def bind(home, month, session_id, source):
    config = config_for(home)
    if not MONTH.fullmatch(month):
        raise ValueError('Month must be YYYY-MM')
    if not isinstance(session_id, str) or not session_id.strip() or len(session_id) > 512:
        raise ValueError('Verified host session ID required')
    with host_lock(home):
        registry = load_registry(home, config['runtime']['agent_id'])
        current = registry['months'].get(month)
        if current:
            if current['session_id'] != session_id:
                raise ValueError('This month already uses a different session')
            return {'status': 'reused', 'month': month, 'session_id': session_id}
        if registry['months'] and source != 'host-created':
            raise ValueError('New month requires a newly created host session')
        if any(entry['session_id'] == session_id for entry in registry['months'].values()):
            raise ValueError('A session cannot span multiple months')
        registry['months'][month] = {'session_id': session_id, 'source': source,
                                     'bound_at': dt.datetime.now(dt.timezone.utc).isoformat()}
        atomic_json(home / 'channels.json', registry)
        return {'status': 'bound', 'month': month, 'session_id': session_id}


def resolve(home, month):
    config = config_for(home)
    if not MONTH.fullmatch(month):
        raise ValueError('Month must be YYYY-MM')
    entry = load_registry(home, config['runtime']['agent_id'])['months'].get(month)
    if entry:
        return {'status': 'bound', 'month': month, 'session_id': entry['session_id']}
    return {'status': 'requires-host-session', 'month': month,
            'instruction': 'Use host native session creation (or verified current session on first install), then bind.'}


def main():
    cli = argparse.ArgumentParser(description='Monthly session registry, never creates/sends sessions')
    cli.add_argument('--agent-home', type=Path, required=True)
    sub = cli.add_subparsers(dest='command', required=True)
    for cmd in ('resolve', 'bind'):
        p = sub.add_parser(cmd)
        p.add_argument('--month')
        if cmd == 'bind':
            p.add_argument('--session-id', required=True)
            p.add_argument('--source', choices=['active', 'host-created'], default='host-created')
    args = cli.parse_args()
    try:
        home = args.agent_home.expanduser()  # don't resolve before symlink checks
        cfg = config_for(home)
        month = args.month or month_for(cfg['schedule']['timezone'])
        result = bind(home, month, args.session_id, args.source) if args.command == 'bind' else resolve(home, month)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
