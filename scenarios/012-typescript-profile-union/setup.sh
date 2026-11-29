#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > README.md <<'SOURCE'
Typed profile migration and admin presentation

A small standalone service. See source and branch-specific operational notes.
SOURCE
cat > model.ts <<'SOURCE'
export interface User { name: string; }
SOURCE
cat > view.ts <<'SOURCE'
import {User} from "./model";
export function render(user: User): string { return user.name; }
SOURCE
git add -A
git commit -qm "Initial service and public API contract"
git branch feature
cat > model.ts <<'SOURCE'
export interface User { profile: { displayName: string | null }; }
export type Result<T> = { ok: true; value: T } | { ok: false; reason: string };
SOURCE
cat > view.ts <<'SOURCE'
import {User, Result} from "./model";
export function render(result: Result<User>): string {
  if (!result.ok) return "Error: " + result.reason;
  return result.value.profile.displayName ?? "Anonymous";
}
SOURCE
mkdir -p docs
cat > docs/api.md <<'SOURCE'
Responses discriminate success with ok and carry value or reason.
SOURCE
git add -A
git commit -qm 'Move profile fields and expose a result union; document API errors'
git checkout -q feature
cat > model.ts <<'SOURCE'
export interface User { name: string | null; admin: boolean; }
SOURCE
cat > view.ts <<'SOURCE'
import {User} from "./model";
export function render(user: User): string {
  return (user.name ?? "Anonymous") + (user.admin ? " [admin]" : "");
}
SOURCE
mkdir -p docs
cat > docs/ui.md <<'SOURCE'
Null names use Anonymous; empty names remain empty. Admins have a badge.
SOURCE
git add -A
git commit -qm 'Support nullable names and admin badges; refresh UI notes'
