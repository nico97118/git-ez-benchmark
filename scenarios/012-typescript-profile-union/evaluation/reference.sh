#!/bin/sh
set -eu
cat > model.ts <<'SOURCE'
export interface User { admin: boolean; profile: { displayName: string | null }; }
export type Result<T> = { ok: true; value: T } | { ok: false; reason: string };
SOURCE
cat > view.ts <<'SOURCE'
import {User, Result} from "./model";
export function render(result: Result<User>): string {
  if (!result.ok) return "Error: " + result.reason;
  return (result.value.profile.displayName ?? "Anonymous") + (result.value.admin ? " [admin]" : "");
}
SOURCE
