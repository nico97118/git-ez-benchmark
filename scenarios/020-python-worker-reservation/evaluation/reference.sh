#!/bin/sh
set -eu
cat > worker.py <<'SOURCE'
def poll(broker, queues, on_failure, timeout=10):
    for queue in queues:
        job = broker.reserve(queue, timeout=timeout)
        if job is None:
            continue
        try:
            job.run()
        except Exception as exc:
            on_failure(queue, job.payload, exc)
        return True
    return False
SOURCE
