#!/bin/sh
set -eu
sed 's/return zip(\*it, strict=True)/return zip(*it)/' more_itertools/recipes.py > edited
mv edited more_itertools/recipes.py
git commit -qam 'Negative control: silent-truncation'
