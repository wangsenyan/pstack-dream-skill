#!/usr/bin/env python3
"""Verify pinned upstream Git blobs and the entire released package's SHA256 manifest."""
import hashlib
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
try:
    vendor = root / 'vendor/pstack'
    upstream = json.loads((root / 'vendor/UPSTREAM_MANIFEST.json').read_text('utf-8'))
    actual = {p.relative_to(vendor).as_posix() for p in vendor.rglob('*') if p.is_file()}
    expected = set(upstream['files'])
    if actual != expected:
        raise ValueError('Upstream file list mismatch: ' + str(sorted(actual ^ expected)[:10]))
    for name, meta in upstream['files'].items():
        data = (vendor / name).read_bytes()
        blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
        if blob != meta['sha'] or len(data) != meta['size']:
            raise ValueError('Upstream blob mismatch: ' + name)
    count = len(list((vendor / 'skills').glob('*/SKILL.md')))
    if count != 60:
        raise ValueError(f'Upstream Skill count expected 60, got {count}')

    package = json.loads((root / 'PACKAGE_MANIFEST.json').read_text('utf-8'))
    actual_files = {p.relative_to(root).as_posix() for p in root.rglob('*')
                    if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'
                    and p.name != 'PACKAGE_MANIFEST.json'}
    expected_files = set(package['files'])
    if actual_files != expected_files:
        raise ValueError('Package file list mismatch: ' + str(sorted(actual_files ^ expected_files)[:10]))
    for name, meta in package['files'].items():
        data = (root / name).read_bytes()
        if len(data) != meta['size'] or hashlib.sha256(data).hexdigest() != meta['sha256']:
            raise ValueError('Package SHA256 mismatch: ' + name)
    print(f'PASS: {len(expected)} byte-exact pstack files, {count} original Skills; '
          f'{len(expected_files)} package files verified; commit {upstream["commit"][:12]}')
except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
    print('FAIL: ' + str(exc), file=sys.stderr)
    sys.exit(1)
