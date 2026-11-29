#!/bin/sh
set -eu
cat > inventory.h <<'SOURCE'
#ifndef INVENTORY_H
#define INVENTORY_H
int available(int stock, int held);
int reserve(int stock, int held, int requested, int minimum);
#endif
SOURCE
cat > inventory.c <<'SOURCE'
#include "inventory.h"
int available(int stock, int held) { return stock > held ? stock - held : 0; }
int reserve(int stock, int held, int requested, int minimum) {
    return requested > 0 && requested >= minimum && requested <= available(stock, held);
}
SOURCE
cat > main.c <<'SOURCE'
#include <stdio.h>
#include <stdlib.h>
#include "inventory.h"
int main(int argc, char **argv) {
    if (argc != 5) return 2;
    int stock = atoi(argv[1]), held = atoi(argv[2]), requested = atoi(argv[3]), minimum = atoi(argv[4]);
    printf("%d\n", reserve(stock, held, requested, minimum));
    return 0;
}
SOURCE
