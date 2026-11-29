#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > README.md <<'SOURCE'
Cursor pagination and archived item filtering

A small standalone service. See source and branch-specific operational notes.
SOURCE
cat > page.go <<'SOURCE'
package main

type Item struct { ID int; Archived bool }
func List(items []Item, limit int) []Item {
    if limit <= 0 { return []Item{} }
    if len(items) < limit { limit = len(items) }
    return items[:limit]
}
SOURCE
git add -A
git commit -qm "Initial service and public API contract"
git branch feature
cat > page.go <<'SOURCE'
package main
import "sort"

type Item struct { ID int; Archived bool }
func List(items []Item, after int, limit int) []Item {
    ordered := append([]Item(nil), items...)
    sort.Slice(ordered, func(i, j int) bool { return ordered[i].ID < ordered[j].ID })
    result := []Item{}
    for _, item := range ordered {
        if item.ID <= after { continue }
        if len(result) >= limit { break }
        result = append(result, item)
    }
    return result
}
SOURCE
mkdir -p docs
cat > docs/paging.md <<'SOURCE'
Exclusive numeric cursor; ascending ID order; do not mutate the input slice.
SOURCE
git add -A
git commit -qm 'Introduce stable cursor pagination; document source ordering'
git checkout -q feature
cat > page.go <<'SOURCE'
package main

type Item struct { ID int; Archived bool }
func List(items []Item, limit int, includeArchived bool) []Item {
    result := []Item{}
    for _, item := range items {
        if item.Archived && !includeArchived { continue }
        if len(result) >= limit { break }
        result = append(result, item)
    }
    return result
}
SOURCE
mkdir -p docs
cat > docs/retention.md <<'SOURCE'
Archived records are hidden unless explicitly included.
SOURCE
git add -A
git commit -qm 'Filter archived records and count visible page size; update retention notes'
