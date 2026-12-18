#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
cat > README.md <<'SOURCE'
A worker polls named queues in priority order. Stop after the first job,
including on failure. Return whether any job was claimed. Broker failures
must propagate. Only exceptions from job execution go to the failure sink.
SOURCE
cat > worker.py <<'SOURCE'
def poll(broker, queues, report):
    for queue in queues:
        job = broker.reserve(queue)
        if job is None:
            continue
        try:
            job.run()
        except Exception as exc:
            report(str(exc))
        return True
    return False
SOURCE
git add -A
git commit -qm 'Establish the public API'
git branch feature

cat > worker.py <<'SOURCE'
def poll(broker, queues, report, timeout=10):
    for queue in queues:
        job = broker.reserve(queue, timeout=timeout)
        if job is None:
            continue
        try:
            job.run()
        except Exception as exc:
            report(str(exc))
        return True
    return False
SOURCE
git add -A
git commit -qm 'Pass timeout to each reservation, default 10 seconds, zero means nonblocking'
git checkout -q feature
cat > worker.py <<'SOURCE'
def poll(broker, queues, on_failure):
    for queue in queues:
        job = broker.reserve(queue)
        if job is None:
            continue
        try:
            job.run()
        except Exception as exc:
            on_failure(queue, job.payload, exc)
        return True
    return False
SOURCE
cat > failures.py <<'SOURCE'
class FailureLog:
    def __init__(self):
        self.events = []

    def __call__(self, queue, payload, cause):
        self.events.append(dict(queue=queue, payload=payload,
                                exception=type(cause).__name__, error=str(cause)))
SOURCE
git add -A
git commit -qm 'Report queue, payload and original exception to the failure log'
