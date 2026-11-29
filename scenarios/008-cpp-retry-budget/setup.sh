#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > retry.hpp <<'SOURCE'
#pragma once
struct Policy { int delay; int attempts; };
int next_delay(const Policy& p, int status, int attempt, int elapsed);
SOURCE
cat > retry.cpp <<'SOURCE'
#include "retry.hpp"
int next_delay(const Policy& p, int status, int attempt, int elapsed) {
    (void)elapsed;
    if (status < 500 || attempt >= p.attempts) return -1;
    return p.delay;
}
SOURCE
cat > main.cpp <<'SOURCE'
#include <cstdlib>
#include <iostream>
#include "retry.hpp"
int main(int argc, char **argv) {
    if (argc != 6) return 2;
    Policy p{std::atoi(argv[1]), std::atoi(argv[2])};
    std::cout << next_delay(p, std::atoi(argv[3]), std::atoi(argv[4]), std::atoi(argv[5])) << "\n";
}
SOURCE
cat > CHANGELOG.md <<'SOURCE'
Retry scheduler.
SOURCE
git add -A
git commit -qm "Initial service and operational notes"
git branch feature
cat > retry.hpp <<'SOURCE'
#pragma once
struct Policy { int delay_ms; int cap_ms; int attempts; };
int next_delay(const Policy& p, int status, int attempt, int elapsed);
SOURCE
cat > retry.cpp <<'SOURCE'
#include <algorithm>
#include "retry.hpp"
int next_delay(const Policy& p, int status, int attempt, int elapsed) {
    (void)elapsed;
    if (status < 500 || attempt >= p.attempts) return -1;
    long long delay = p.delay_ms;
    for (int i = 0; i < attempt && delay < p.cap_ms; ++i) delay = std::min(delay * 2, (long long)p.cap_ms);
    return (int)std::min(delay, (long long)p.cap_ms);
}
SOURCE
cat > main.cpp <<'SOURCE'
#include <cstdlib>
#include <iostream>
#include "retry.hpp"
int main(int argc, char **argv) {
    if (argc != 7) return 2;
    Policy p{std::atoi(argv[1]), std::atoi(argv[2]), std::atoi(argv[3])};
    std::cout << next_delay(p, std::atoi(argv[4]), std::atoi(argv[5]), std::atoi(argv[6])) << "\n";
}
SOURCE
cat > CHANGELOG.md <<'SOURCE'
Backoff is in milliseconds and saturates at cap.
SOURCE
git add -A
git commit -qm 'Make backoff exponential in milliseconds; rename config and update notes'
git checkout -q feature
cat > retry.hpp <<'SOURCE'
#pragma once
struct Policy { int delay; int attempts; int budget_ms; };
int next_delay(const Policy& p, int status, int attempt, int elapsed);
SOURCE
cat > retry.cpp <<'SOURCE'
#include "retry.hpp"
int next_delay(const Policy& p, int status, int attempt, int elapsed) {
    if ((status < 500 && status != 429) || attempt >= p.attempts) return -1;
    if (elapsed + p.delay > p.budget_ms) return -1;
    return p.delay;
}
SOURCE
cat > main.cpp <<'SOURCE'
#include <cstdlib>
#include <iostream>
#include "retry.hpp"
int main(int argc, char **argv) {
    if (argc != 7) return 2;
    Policy p{std::atoi(argv[1]), std::atoi(argv[2]), std::atoi(argv[3])};
    std::cout << next_delay(p, std::atoi(argv[4]), std::atoi(argv[5]), std::atoi(argv[6])) << "\n";
}
SOURCE
mkdir -p docs
cat > docs/oncall.md <<'SOURCE'
429 responses may be retried within the total deadline.
SOURCE
git add -A
git commit -qm 'Handle throttling and enforce retry deadline; clean include comments'
