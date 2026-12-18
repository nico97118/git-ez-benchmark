#!/bin/sh
set -eu
sed "/^    'distinct_derangements_by_value',/d" more_itertools/more.pyi > edited
mv edited more_itertools/more.pyi
git commit -qam 'Negative control: missing-export'
