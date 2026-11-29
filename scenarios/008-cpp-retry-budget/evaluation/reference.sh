#!/bin/sh
set -eu
cat > retry.hpp <<'SOURCE'
#pragma once
struct Policy { int delay_ms; int cap_ms; int attempts; int budget_ms; };
int next_delay(const Policy& p, int status, int attempt, int elapsed);
SOURCE
cat > retry.cpp <<'SOURCE'
#include <algorithm>
#include "retry.hpp"
int next_delay(const Policy& p, int status, int attempt, int elapsed) {
    if ((status < 500 && status != 429) || attempt >= p.attempts) return -1;
    long long delay = p.delay_ms;
    for (int i = 0; i < attempt && delay < p.cap_ms; ++i) delay = std::min(delay * 2, (long long)p.cap_ms);
    delay = std::min(delay, (long long)p.cap_ms);
    if ((long long)elapsed + delay > p.budget_ms) return -1;
    return (int)delay;
}
SOURCE
cat > main.cpp <<'SOURCE'
#include <cstdlib>
#include <iostream>
#include "retry.hpp"
int main(int argc, char **argv) {
    if (argc != 8) return 2;
    Policy p{std::atoi(argv[1]), std::atoi(argv[2]), std::atoi(argv[3]), std::atoi(argv[4])};
    std::cout << next_delay(p, std::atoi(argv[5]), std::atoi(argv[6]), std::atoi(argv[7])) << "\n";
}
SOURCE
