#!/bin/sh
set -eu
cat > page.go <<'SOURCE'
package main
import "sort"

type Item struct { ID int; Archived bool }
func List(items []Item, after int, limit int, includeArchived bool) []Item {
    ordered := append([]Item(nil), items...)
    sort.Slice(ordered, func(i, j int) bool { return ordered[i].ID < ordered[j].ID })
    result := []Item{}
    for _, item := range ordered {
        if item.ID <= after { continue }
        if item.Archived && !includeArchived { continue }
        if len(result) >= limit { break }
        result = append(result, item)
    }
    return result
}
SOURCE
