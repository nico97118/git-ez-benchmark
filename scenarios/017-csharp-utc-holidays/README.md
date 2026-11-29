# UTC scheduling and holiday exclusions

A C# scheduler migrates to offset-aware timestamps and UTC weekdays while
a feature branch adds holiday exclusions using local date handling. Keep the
calendar basis consistent for both weekday and holiday decisions.

`Schedule.CanRun(DateTimeOffset at, HashSet<string> holidays)` is true only on
UTC weekdays that are not listed as invariant yyyy-MM-dd UTC holiday dates.
Mono compiles the standalone C# fixture; no modern .NET-specific API is assumed.

Both merge and rebase must produce native conflicts. The history mixes code
changes with documentation or operational changes. Hidden tests independently
check baseline, upstream, feature and interaction behavior. Native ours/theirs
and the targeted `local-holiday-date` resolution must fail functional qualification;
the targeted resolution must remain valid. Reference matching is not required.

Requires `scripts/build-image.sh --polyglot` after building the foundation image.
No network, package installation or model call occurs during qualification.
This is a synthetic maintenance integration, not a level-5 historical case.
