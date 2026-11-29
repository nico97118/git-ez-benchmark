#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > README.md <<'SOURCE'
HTTP route boundaries and method matching

A small standalone service. See source and branch-specific operational notes.
SOURCE
cat > Route.java <<'SOURCE'
public class Route {
    public static boolean matches(String prefix, String path) {
        return path.startsWith(prefix);
    }
}
SOURCE
git add -A
git commit -qm "Initial service and public API contract"
git branch feature
cat > Route.java <<'SOURCE'
import java.net.URI;
public class Route {
    public static boolean matches(String prefix, String path) {
        String clean = URI.create(path).getPath();
        return prefix.equals("/") || clean.equals(prefix) || clean.startsWith(prefix + "/");
    }
}
SOURCE
mkdir -p docs
cat > docs/security.md <<'SOURCE'
A route prefix must end at a path segment boundary.
SOURCE
git add -A
git commit -qm 'Enforce path segment boundaries and ignore queries; update security notes'
git checkout -q feature
cat > Route.java <<'SOURCE'
public class Route {
    public static boolean matches(String prefix, String path, String allowed, String method) {
        boolean verb = allowed.equals("*") || allowed.equals(method) || (allowed.equals("GET") && method.equals("HEAD"));
        return verb && path.startsWith(prefix);
    }
}
SOURCE
mkdir -p docs
cat > docs/methods.md <<'SOURCE'
HEAD may use a GET route; * accepts all methods.
SOURCE
git add -A
git commit -qm 'Add HTTP methods and HEAD fallback; refresh routing docs'
