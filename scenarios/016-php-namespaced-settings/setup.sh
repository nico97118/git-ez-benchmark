#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > README.md <<'SOURCE'
Namespaced settings and explicit null values

A small standalone service. See source and branch-specific operational notes.
SOURCE
cat > settings.php <<'SOURCE'
<?php
function setting(array $config, string $key, $default) {
    return $config[$key] ?? $default;
}
SOURCE
git add -A
git commit -qm "Initial service and public API contract"
git branch feature
cat > settings.php <<'SOURCE'
<?php
function setting(array $config, string $key, $default) {
    return array_key_exists($key, $config) ? $config[$key] : $default;
}
SOURCE
mkdir -p docs
cat > docs/nulls.md <<'SOURCE'
Explicit null is a configured value, not an absent key.
SOURCE
git add -A
git commit -qm 'Preserve explicitly configured null; document disabled settings'
git checkout -q feature
cat > settings.php <<'SOURCE'
<?php
function setting(array $config, string $section, string $key, $default) {
    return $config[$section][$key] ?? $default;
}
SOURCE
mkdir -p docs
cat > docs/namespaces.md <<'SOURCE'
Settings are grouped by section; missing sections use caller defaults.
SOURCE
git add -A
git commit -qm 'Separate web and jobs configuration namespaces; update deployment notes'
