#!/bin/sh
set -eu
cat > Route.java <<'SOURCE'
import java.net.URI;
public class Route {
    public static boolean matches(String prefix, String path, String allowed, String method) {
        String clean = URI.create(path).getPath();
        boolean verb = allowed.equals("*") || allowed.equals(method) || (allowed.equals("GET") && method.equals("HEAD"));
        return verb && (prefix.equals("/") || clean.equals(prefix) || clean.startsWith(prefix + "/"));
    }
}
SOURCE
