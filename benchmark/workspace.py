"""Fresh deterministic native repositories; no repair/reset reuse."""
import os
import shutil
from pathlib import Path
from .common import clean_env, dump, git, identifier, inside, process, read

MARKER = '.benchmark-workspace.json'


def state(repo):
    refs = git(repo, 'for-each-ref', '--format=%(refname) %(objectname)')
    return {'head': git(repo, 'rev-parse', 'HEAD'),
            'git_version': git(repo, '--version'),
            'config': git(repo, 'config', '--local', '--list'),
            'branch': git(repo, 'symbolic-ref', '--short', 'HEAD', check=False),
            'refs': dict(line.split(' ', 1) for line in refs.splitlines()),
            'status': git(repo, 'status', '--porcelain=v1', '--untracked-files=all'),
            'unmerged': git(repo, 'ls-files', '-u'),
            'unfinished': [name for name in ['MERGE_HEAD', 'rebase-merge', 'rebase-apply', 'CHERRY_PICK_HEAD'] if (Path(repo) / '.git' / name).exists()]}


def prepare(root, directory, data, op, destination=None):
    base = Path(root) / 'workspaces'
    if base.is_symlink():
        raise ValueError('Workspace root must not be a symlink')
    base.mkdir(exist_ok=True)
    destination = destination or identifier(data['id'])
    workspace = inside(base, destination)
    workspace.mkdir()  # Never overwrite a previous execution.
    dump(workspace / MARKER, {'scenario': data['id'], 'root': str(base.resolve())})
    repo = workspace / 'repository'
    repo.mkdir()
    definition = data['repository']
    if definition.get('network'):
        raise ValueError('Network-dependent preparation is not supported; provide a self-contained bundle')
    if definition['type'] == 'generated':
        setup = inside(directory, definition['setup'])
        result = process(['sh', setup], cwd=repo, env=clean_env(), timeout=data.get('timeouts', {}).get('preparation', 60))
        if result['exit_code'] or result['timeout']:
            raise RuntimeError(f'Preparation failed: {result}')
    else:
        bundle = inside(directory, definition['bundle'])
        git(repo, 'clone', '--no-local', str(bundle), '.')
        # Clone all branch heads, without adding any reference solutions.
        heads = git(repo, 'for-each-ref', '--format=%(refname:strip=3)', 'refs/remotes/origin').splitlines()
        for head in heads:
            if head != 'HEAD':
                git(repo, 'branch', '-f', head, 'refs/remotes/origin/' + head, check=False)
        git(repo, 'remote', 'remove', 'origin')
    if not (repo / '.git').is_dir() or (repo / '.git').is_symlink():
        raise ValueError('Scenario must create a standalone repository')
    if (repo / '.git/objects/info/alternates').exists():
        raise ValueError('External object stores are forbidden')
    git(repo, 'config', 'user.name', 'Benchmark')
    git(repo, 'config', 'user.email', 'bench@example.invalid')
    git(repo, 'config', 'core.autocrlf', 'false')
    # Bind mounts can report different inode/ctime data on macOS and Linux.
    git(repo, 'config', 'core.trustctime', 'false')
    git(repo, 'config', 'core.checkStat', 'minimal')
    git(repo, 'config', 'core.hooksPath', '/dev/null')
    git(repo, 'config', 'commit.gpgsign', 'false')
    git(repo, 'config', 'rerere.enabled', str(definition.get('rerere', False)).lower())
    git(repo, 'checkout', op['checkout'])
    initial = state(repo)
    if initial['status'] or initial['unfinished']:
        raise ValueError('Preparation must produce a clean, idle repository')
    git(repo, 'rev-parse', '--verify', op['target'])
    # No symlinks escaping the prepared repository, including Git internals.
    for p in repo.rglob('*'):
        if p.is_symlink() and not p.resolve().is_relative_to(repo.resolve()):
            raise ValueError(f'External symlink in prepared repository: {p}')
    dump(workspace / 'initial.json', initial)
    return workspace, repo, initial


def delete_workspace(root, path):
    base = Path(root) / 'workspaces'
    if base.is_symlink():
        raise ValueError('Workspace root must not be a symlink')
    base = base.resolve()
    candidate = Path(path)
    if candidate.is_symlink():
        raise ValueError('Refusing symlink workspace')
    target = inside(base, candidate.resolve())
    if target.parent != base or not (target / MARKER).is_file():
        raise ValueError('Not a benchmark-managed workspace')
    if read(target / MARKER).get('root') != str(base):
        raise ValueError('Workspace marker does not match root')
    shutil.rmtree(target)


def manual(root, directory, data, op, reset=False):
    name = 'manual-' + data['id']
    previous = Path(root) / 'workspaces' / name
    if previous.exists():
        if not reset:
            raise ValueError('Manual workspace exists; use reset to recreate it')
        delete_workspace(root, previous)
    return prepare(root, directory, data, op, name)
