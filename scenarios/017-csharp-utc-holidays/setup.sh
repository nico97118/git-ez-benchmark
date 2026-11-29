#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > README.md <<'SOURCE'
UTC scheduling and holiday exclusions

A small standalone service. See source and branch-specific operational notes.
SOURCE
cat > Schedule.cs <<'SOURCE'
using System;
public class Schedule {
    public static bool CanRun(DateTime at) {
        return at.DayOfWeek != DayOfWeek.Saturday && at.DayOfWeek != DayOfWeek.Sunday;
    }
}
SOURCE
git add -A
git commit -qm "Initial service and public API contract"
git branch feature
cat > Schedule.cs <<'SOURCE'
using System;
public class Schedule {
    public static bool CanRun(DateTimeOffset at) {
        var day = at.UtcDateTime.DayOfWeek;
        return day != DayOfWeek.Saturday && day != DayOfWeek.Sunday;
    }
}
SOURCE
mkdir -p docs
cat > docs/timezones.md <<'SOURCE'
Worker scheduling is based on the UTC calendar day.
SOURCE
git add -A
git commit -qm 'Use offset-aware UTC schedule dates; update worker operations docs'
git checkout -q feature
cat > Schedule.cs <<'SOURCE'
using System;
using System.Collections.Generic;
using System.Globalization;
public class Schedule {
    public static bool CanRun(DateTime at, HashSet<string> holidays) {
        return at.DayOfWeek != DayOfWeek.Saturday && at.DayOfWeek != DayOfWeek.Sunday
            && !holidays.Contains(at.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
    }
}
SOURCE
mkdir -p docs
cat > docs/holidays.md <<'SOURCE'
Holiday keys use invariant yyyy-MM-dd calendar dates.
SOURCE
git add -A
git commit -qm 'Exclude configured holidays and tidy scheduler docs'
