#!/bin/sh
set -eu
# Treat a nil replacement as success even when MarshalYAML returned an error.
sed '/v, err := m.MarshalYAML()/{n;s/if err != nil {/if err != nil \&\& v != nil {/;}' encode.go > encode.tmp
mv encode.tmp encode.go
git commit -qam 'Negative control: swallow marshaler error'
