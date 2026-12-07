#!/usr/bin/env python3
"""Non-destructive installer for original pstack + Dream; preserve upstream paths.

The 60 upstream Skills are relative symlinks into an immutable local pstack tree,
so original ../../README.md and docs/guide relative references remain valid.
"""
import argparse
import filecmp
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'vendor/pstack'
DREAM = ROOT / 'dream'


def skill_name(skill_md):
    try:
        lines = skill_md.read_text('utf-8').splitlines()
    except (OSError, UnicodeError):
        return None
    if not lines or lines[0].strip() != '---':
        return None
    for line in lines[1:]:
        if line.strip() == '---':
            break
        if line.startswith('name:'):
            return line.partition(':')[2].strip().strip('"\'')
    return None


def tree_identical(left, right):
    if not right.is_dir() or right.is_symlink():
        return False
    def files(root):
        return {p.relative_to(root).as_posix(): p for p in root.rglob('*')
                if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
    files1 = files(left)
    files2 = files(right)
    return files1.keys() == files2.keys() and all(filecmp.cmp(p, files2[k], shallow=False) for k, p in files1.items())


def plan(skills_dir):
    upstream_target = skills_dir / '.pstack-upstream'
    if not (UPSTREAM / 'skills/poteto-mode/SKILL.md').is_file() or skill_name(DREAM / 'SKILL.md') != 'dream-engine':
        raise ValueError('Bundle missing original pstack or Dream Engine')
    if not upstream_target.exists() and not upstream_target.is_symlink():
        upstream_state = 'INSTALL_UPSTREAM'
    elif tree_identical(UPSTREAM, upstream_target):
        upstream_state = 'REUSE_UPSTREAM_EXACT'
    else:
        upstream_state = 'CONFLICT_UPSTREAM'
    states = [(upstream_state, UPSTREAM, upstream_target)]
    for src in sorted((UPSTREAM / 'skills').iterdir()):
        if not src.is_dir():
            continue
        dst = skills_dir / src.name
        if skill_name(src / 'SKILL.md') is None:
            raise ValueError('Upstream skill has no name: ' + src.name)
        if not dst.exists() and not dst.is_symlink():
            state = 'INSTALL_LINK'
        elif dst.is_symlink() and dst.resolve() == (upstream_target / 'skills' / src.name).resolve():
            state = 'REUSE_LINK'
        elif dst.is_dir() and skill_name(dst / 'SKILL.md') == skill_name(src / 'SKILL.md'):
            state = 'REUSE_FLAT_NEEDS_REFERENCE_CHECK' if tree_identical(src, dst) else 'REUSE_UNVERIFIED'
        else:
            state = 'CONFLICT'
        states.append((state, src, dst))
    dst = skills_dir / 'dream-engine'
    if not dst.exists() and not dst.is_symlink():
        state = 'INSTALL_DREAM'
    elif tree_identical(DREAM, dst):
        state = 'REUSE_DREAM_EXACT'
    elif dst.is_dir() and skill_name(dst / 'SKILL.md') == 'dream-engine':
        state = 'CONFLICT_DREAM_VERSION'
    else:
        state = 'CONFLICT'
    states.append((state, DREAM, dst))
    return states


def install(skills_dir, items):
    failures = {'CONFLICT', 'CONFLICT_UPSTREAM', 'CONFLICT_DREAM_VERSION'}
    if any(state in failures for state, _, _ in items):
        raise ValueError('Conflict: existing assets remain untouched; review version/change before any install')
    skills_dir.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for state, src, dst in items:
            if state == 'INSTALL_UPSTREAM':
                temp = skills_dir / '.pstack-upstream.incoming'
                if temp.exists() or temp.is_symlink():
                    raise ValueError('Pre-existing staging path: ' + str(temp))
                shutil.copytree(src, temp)
                try:
                    temp.rename(dst)
                except Exception:
                    shutil.rmtree(temp)
                    raise
                created.append(dst)
            elif state == 'INSTALL_LINK':
                relative = Path('.pstack-upstream') / 'skills' / src.name
                dst.symlink_to(relative, target_is_directory=True)
                created.append(dst)
            elif state == 'INSTALL_DREAM':
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
                created.append(dst)
    except Exception:
        for dst in reversed(created):
            if dst.is_symlink():
                dst.unlink()
            elif dst.is_dir():
                shutil.rmtree(dst)
        raise
    return created


def main():
    cli = argparse.ArgumentParser(description='Reuse pstack if present; never overwrite installed Skills')
    cli.add_argument('--skills-dir', type=Path, default=Path('~/.agents/skills'))
    cli.add_argument('--plan', action='store_true')
    args = cli.parse_args()
    target = args.skills_dir.expanduser().resolve()
    try:
        subprocess.run([sys.executable, str(ROOT / 'scripts/verify.py')], check=True,
                       capture_output=True, text=True)
        items = plan(target)
        for state, _, dst in items:
            print(f'{state}\t{dst}')
        if args.plan:
            return
        created = install(target, items)
        uncertain = [str(dst) for state, _, dst in items if state in ('REUSE_UNVERIFIED', 'REUSE_FLAT_NEEDS_REFERENCE_CHECK')]
        print(f'DONE: {len(created)} newly installed; {len(items) - len(created)} reused; source links preserved')
        if uncertain:
            print('PARTIAL: Reused flat/custom pstack Skills need host compatibility and relative-reference checks before activation:',
                  *uncertain, sep='\n', file=sys.stderr)
            sys.exit(3)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print('BLOCKED: ' + str(exc), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
