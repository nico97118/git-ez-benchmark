"""Scripted OpenAI-compatible endpoint, adapted from git-ez-go's public tests.

SPDX-License-Identifier: GPL-3.0-only
Protocol reference: git-ez-go c965007, internal/agent/agent_test.go.
This is a deterministic test server, not a provider client or real model.
"""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading


def read_file():
    return {'name': 'read_file', 'args': {'filePath': 'app.py'}}


def write_file(content):
    return {'name': 'write_file', 'args': {'filePath': 'app.py', 'content': content}}


def finish():
    return {'name': 'finish', 'args': {'rationale': 'Preserve both branches', 'confidence': 0.95}}


def success_steps():
    return [read_file(), write_file('def greeting(name):\n    return "Hi " + name.strip()\n'), finish()]


@contextmanager
def endpoint(routes):
    indexes = {mode: 0 for mode in routes}
    requests = []
    lock = threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 4 * 1024 * 1024:
                self.send_error(400)
                return
            request = json.loads(self.rfile.read(size))
            mode = self.path.split('/')[1]
            with lock:
                requests.append({'mode': mode})  # Never retain request prompts or credentials.
                index = indexes.get(mode, 0)
                steps = routes.get(mode, [])
                step = steps[index] if index < len(steps) else {'status': 400}
                indexes[mode] = index + 1
                call_id = f'fixture-{mode}-{index}'
            self.send_response(step.get('status', 200))
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            if 'status' in step:
                self.wfile.write(json.dumps({'error': {'message': 'Synthetic failure', 'type': 'fixture'}}).encode())
                return
            calls = []
            if 'name' in step:
                calls = [{'id': call_id, 'type': 'function', 'function': {
                    'name': step['name'], 'arguments': json.dumps(step['args'])}}]
            response = {'id': call_id, 'object': 'chat.completion', 'model': 'fixture',
                        'choices': [{'index': 0, 'finish_reason': 'tool_calls' if calls else 'stop',
                                     'message': {'role': 'assistant', 'content': step.get('text', ''), 'tool_calls': calls}}],
                        'usage': {'prompt_tokens': 10, 'completion_tokens': 1, 'total_tokens': 11}}
            self.wfile.write(json.dumps(response).encode())
    server = ThreadingHTTPServer(('0.0.0.0', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
