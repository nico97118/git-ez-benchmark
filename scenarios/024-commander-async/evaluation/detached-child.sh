#!/bin/sh
set -eu
# Root actions still work, but the root stops waiting for subcommands.
sed 's/rootCommand\._actionResults\.push/self._actionResults.push/' index.js > edited
mv edited index.js
git commit -qam 'Negative control: detach subcommand actions'
