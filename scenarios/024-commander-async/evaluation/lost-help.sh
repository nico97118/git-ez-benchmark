#!/bin/sh
set -eu
sed '/^    outputHelpIfRequested(this, unknown);/d' index.js > edited
mv edited index.js
git commit -qam 'Negative control: ignore help before root dispatch'
