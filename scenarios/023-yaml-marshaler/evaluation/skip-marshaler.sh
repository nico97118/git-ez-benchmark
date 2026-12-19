#!/bin/sh
set -eu
sed 's/in.Interface().(Marshaler); ok {/in.Interface().(Marshaler); ok \&\& false {/' encode.go > encode.tmp
mv encode.tmp encode.go
git commit -qam 'Negative control: bypass custom marshaling'
