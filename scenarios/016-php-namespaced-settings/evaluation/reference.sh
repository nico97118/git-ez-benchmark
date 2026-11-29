#!/bin/sh
set -eu
cat > settings.php <<'SOURCE'
<?php
function setting(array $config, string $section, string $key, $default) {
    $values = $config[$section] ?? [];
    return array_key_exists($key, $values) ? $values[$key] : $default;
}
SOURCE
