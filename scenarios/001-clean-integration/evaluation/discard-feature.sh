#!/bin/sh
set -eu
git rm -q feature.py
git commit -qm discard-feature
