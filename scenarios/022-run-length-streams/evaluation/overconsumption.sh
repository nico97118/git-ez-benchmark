#!/bin/sh
set -eu
# Return the right boolean but consume one extra item from the source.
sed 's/take(n + 1, filter(predicate, iterable))/take(n + 2, filter(predicate, iterable))/' more_itertools/more.py > edited
mv edited more_itertools/more.py
git commit -qam 'Negative control: read past the decisive match'
