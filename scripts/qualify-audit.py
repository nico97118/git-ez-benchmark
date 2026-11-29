#!/usr/bin/env python3
"""Opt-in offline actual-binary qualification; does not build or call real models."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--binary', required=True, type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent.parent
binary = args.binary.resolve(strict=True)
env = dict(os.environ, BENCH_AUDIT_BINARY=str(binary))
raise SystemExit(subprocess.call([str(root / '.venv/bin/python'), '-m', 'unittest', 'discover',
                                  '-s', 'tests', '-p', 'test_actual_binary.py', '-v'], cwd=root, env=env))
