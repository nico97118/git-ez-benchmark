"""Exercise one polling cycle without Redis, sleeping or network access."""
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, '/repository')
checks = []


def check(key, description, test, category='functional'):
    try:
        ok = test()
    except Exception:
        ok = False
    checks.append(dict(id=key, description=description, category=category,
                       status='PASS' if ok else 'FAIL'))


def load():
    global poll, FailureLog
    from worker import poll
    from failures import FailureLog
    return True


def idle(**options):
    calls = []

    def reserve(queue, timeout):
        calls.append((queue, timeout))

    found = poll(SimpleNamespace(reserve=reserve), ['fast', 'slow'], Mock(), **options)
    return found is False and calls == [(q, options.get('timeout', 10)) for q in ('fast', 'slow')]


def process(fail):
    cause = LookupError('expired')
    job = SimpleNamespace(payload={'id': 42}, run=Mock(side_effect=cause if fail else None))
    reserve = Mock(side_effect=[None, job])
    log = FailureLog()
    sink = Mock(wraps=log)
    found = poll(SimpleNamespace(reserve=reserve), ['fast', 'slow', 'last'], sink)
    if found is not True or job.run.call_count != 1 or reserve.call_count != 2:
        return False
    if not fail:
        return not sink.called
    sink.assert_called_once_with('slow', job.payload, cause)
    return log.events == [dict(queue='slow', payload={'id': 42}, exception='LookupError', error='expired')]


def offline():
    sink = Mock()
    error = ConnectionError()
    try:
        poll(SimpleNamespace(reserve=Mock(side_effect=error)), ['fast'], sink)
    except ConnectionError as caught:
        return caught is error and not sink.called
    return False


check('import', 'Worker and failure log load', load, 'validity')
check('default', 'Default wait applies to every queue', idle)
check('zero', 'Nonblocking polls stay nonblocking', lambda: idle(timeout=0))
check('override', 'Forward the configured delay', lambda: idle(timeout=2.5))
check('success', 'Stop after the first claimed job', lambda: process(False))
check('failure', 'Deliver the original exception and job context once', lambda: process(True))
check('broker', 'Do not misclassify broker outages as job failures', offline)
print(json.dumps(dict(schema_version=1, checks=checks)))
