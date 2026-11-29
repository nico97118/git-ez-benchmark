#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > inventory.h <<'SOURCE'
#ifndef INVENTORY_H
#define INVENTORY_H
int available(int stock);
int reserve(int stock, int requested);
#endif
SOURCE
cat > inventory.c <<'SOURCE'
#include "inventory.h"
int available(int stock) { return stock; }
int reserve(int stock, int requested) {
    return requested > 0 && requested <= available(stock);
}
SOURCE
cat > main.c <<'SOURCE'
#include <stdio.h>
#include <stdlib.h>
#include "inventory.h"
int main(int argc, char **argv) {
    if (argc != 3) return 2;
    int stock = atoi(argv[1]), requested = atoi(argv[2]);
    printf("%d\n", reserve(stock, requested));
    return 0;
}
SOURCE
cat > README.md <<'SOURCE'
Inventory reservation CLI.
SOURCE
mkdir -p ops
cat > ops/stock.txt <<'SOURCE'
Stock is physical warehouse quantity.
SOURCE
git add -A
git commit -qm "Initial service and operational notes"
git branch feature
cat > inventory.h <<'SOURCE'
#ifndef INVENTORY_H
#define INVENTORY_H
int available(int stock, int held);
int reserve(int stock, int held, int requested);
#endif
SOURCE
cat > inventory.c <<'SOURCE'
#include "inventory.h"
int available(int stock, int held) { return stock > held ? stock - held : 0; }
int reserve(int stock, int held, int requested) {
    return requested > 0 && requested <= available(stock, held);
}
SOURCE
cat > main.c <<'SOURCE'
#include <stdio.h>
#include <stdlib.h>
#include "inventory.h"
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    int stock = atoi(argv[1]), held = atoi(argv[2]), requested = atoi(argv[3]);
    printf("%d\n", reserve(stock, held, requested));
    return 0;
}
SOURCE
mkdir -p ops
cat > ops/stock.txt <<'SOURCE'
Stock is physical quantity; held stock is unavailable.
SOURCE
git add -A
git commit -qm 'Subtract held inventory; update API callers and ops notes'
git checkout -q feature
cat > inventory.h <<'SOURCE'
#ifndef INVENTORY_H
#define INVENTORY_H
int available(int stock);
int reserve(int stock, int requested, int minimum);
#endif
SOURCE
cat > inventory.c <<'SOURCE'
#include "inventory.h"
int available(int stock) { return stock; }
int reserve(int stock, int requested, int minimum) {
    return requested > 0 && requested >= minimum && requested <= available(stock);
}
SOURCE
cat > main.c <<'SOURCE'
#include <stdio.h>
#include <stdlib.h>
#include "inventory.h"
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    int stock = atoi(argv[1]), requested = atoi(argv[2]), minimum = atoi(argv[3]);
    printf("%d\n", reserve(stock, requested, minimum));
    return 0;
}
SOURCE
cat > README.md <<'SOURCE'
Wholesale inventory reservation CLI.
SOURCE
git add -A
git commit -qm 'Add wholesale batch minimum and tidy CLI docs'
