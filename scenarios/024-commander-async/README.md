# Commander default dispatch meets asynchronous actions

The `dispatch` branch separates the root action from wildcard listeners. An
optional root argument can be absent even when subcommands exist. Meanwhile
`async-actions` adds `parseAsync`, collects action results on the root and
renames the help helper. These changes compose. Dispatch decides which action
runs and parsing waits for that action to finish.

Git reports conflicts in `index.js` and `tests/command.action.test.js`.
Following the renamed helper alone misses the event dispatch changes. The two
new regression tests also share a closing brace in the conflict.

## Offline checks

Run `./bench qualify 024` with the polyglot image. Independent Node.js probes
exercise optional arguments, wildcard handling, subcommand results, promise
rejection, help and option parsing. The async checks hold an action open until
the next event-loop turn, then release it. Each probe runs in its own process
so early CLI exits cannot count as success.

The [action test adapter](evaluation/action-tests.cjs) runs the eleven historical
action cases with Node assertions. It implements only the mock and matcher
operations used by this file. The full Jest and TypeScript suites are outside
the evaluation. Both parent selections fail. Three narrower controls drop the
child result, discard an incoming test or skip the help check.

## Provenance

[Commander.js merge](https://github.com/tj/commander.js/commit/491b2e48ad9f0aaec665199377401adb2116bfd9)
under the [MIT license](LICENSE). The bundle retains 845 commits and the two
original parents under local branch labels.

| Ref | Original object | Exclusive commits |
| --- | --- | ---: |
| `dispatch` | `80b3587e3c4d5b51463a7cc95a803f2082d946f2` | 3 |
| `async-actions` | `40929568a6936c59ff0cac873254a6f8cc1dc8ee` | 16 |
| Merge base | `03e77df852eda1ffbc71a0b35744be33c247ff8b` | |

To rebuild, set both heads in a trusted clone and run
`git bundle create repository.bundle refs/heads/dispatch refs/heads/async-actions`.
The [reference patch](evaluation/reference.patch) is the upstream first-parent
diff for the two conflicted files. Only the reference must reproduce the
historical tree. Neither that tree nor the merge commit is in the bundle.
