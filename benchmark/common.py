"""Small shared filesystem/process primitives; no implicit retries."""
import hashlib
import json
import os
import re
import signal
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier(prefix):
    return prefix + '-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid.uuid4().hex[:12]


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    publish(path, json.dumps(value, indent=2, sort_keys=True) + '\n')


def publish(path, content):
    temp = NamedTemporaryFile('w', dir=path.parent, encoding='utf-8', delete=False)
    try:
        with temp:
            temp.write(content)
        Path(temp.name).replace(path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def read(path):
    return json.loads(Path(path).read_text())


def fingerprint(path):
    path = Path(path)
    h = hashlib.sha256()
    files = [path] if path.is_file() else sorted(p for p in path.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for file in files:
        h.update(str(file.relative_to(path) if path.is_dir() else file.name).encode())
        h.update(b'\0' + file.read_bytes() + b'\0')
    return h.hexdigest()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clean_env():
    return {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': '/nonexistent',
            'LC_ALL': 'C', 'LANG': 'C', 'TZ': 'UTC', 'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_TERMINAL_PROMPT': '0',
            'GIT_AUTHOR_NAME': 'Benchmark', 'GIT_AUTHOR_EMAIL': 'bench@example.invalid',
            'GIT_COMMITTER_NAME': 'Benchmark', 'GIT_COMMITTER_EMAIL': 'bench@example.invalid',
            'GIT_AUTHOR_DATE': '2000-01-01T00:00:00+0000',
            'GIT_COMMITTER_DATE': '2000-01-01T00:00:00+0000', 'GIT_EDITOR': 'true',
            'GIT_SEQUENCE_EDITOR': 'true', 'PYTHONDONTWRITEBYTECODE': '1'}


def process(command, cwd=None, env=None, timeout=60):
    started = now()
    tick = time.monotonic()
    p = subprocess.Popen([str(x) for x in command], cwd=cwd, env=env or clean_env(),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    timed_out = False
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(p.pid, signal.SIGKILL)
        out, err = p.communicate()
    except BaseException:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        raise
    return {'command': [str(x) for x in command], 'started': started, 'ended': now(),
            'duration': time.monotonic() - tick, 'exit_code': p.returncode,
            'timeout': timed_out, 'stdout': out.decode(errors='replace'), 'stderr': err.decode(errors='replace')}


def git(repo, *args, check=True):
    result = process(['git', '-C', repo, *args])
    if check and result['exit_code']:
        raise RuntimeError(result['stderr'])
    return result['stdout'].strip()


def inside(base, relative):
    base = Path(base).resolve()
    path = (base / relative).resolve()
    if path == base or not path.is_relative_to(base):
        raise ValueError(f'Path escapes managed directory: {relative}')
    return path


def redact(value, secrets=()):
    if isinstance(value, dict):
        return {k: ('[REDACTED]' if re.search(r'(?i)(api.?key$|token$|password|secret|authorization)', k) else redact(v, secrets)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, secrets) for v in value]
    if isinstance(value, str):
        for secret in sorted((s for s in secrets if s), key=len, reverse=True):
            value = value.replace(secret, '[REDACTED]')
        value = re.sub(r'(?i)(bearer\s+)[^\s"\x27]+', r'\1[REDACTED]', value)
        value = re.sub(r'(https?://)[^/@\s]+:[^/@\s]+@', r'\1[REDACTED]@', value)
        value = re.sub(r'(?i)([?&](?:key|api_key|token|secret)=)[^&\s]+', r'\1[REDACTED]', value)
    return value
