#!/bin/sh
set -eu
cat > Schedule.cs <<'SOURCE'
using System;
using System.Collections.Generic;
using System.Globalization;
public class Schedule {
    public static bool CanRun(DateTimeOffset at, HashSet<string> holidays) {
        var utc = at.UtcDateTime;
        var day = utc.DayOfWeek;
        return day != DayOfWeek.Saturday && day != DayOfWeek.Sunday
            && !holidays.Contains(utc.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
    }
}
SOURCE
