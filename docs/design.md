# farzet: design

## Why
Coding agents guess silently ("every user has an email"). Tests pass, real data
breaks the guess weeks later, and by then nobody remembers it was a guess.
farzet makes the guess part of the code, checks it while the program runs, and
tells the next agent session which guesses were wrong.

## Goals
- One function an agent can use correctly after reading one example.
- Never crash or noticeably slow down the host program.
- Work across threads, processes and restarts, with no server and no dependencies.
- Keep production data out of the record, and out of the agent's context, by default.

## Non-goals
Hosted dashboard, alerting, finding assumptions automatically.

## Approaches considered
1. **Log lines, parsed later.** Simple, but needs log access and loses the total
   number of checks, so "9 of 412" is impossible.
2. **One JSON file per process.** No locking, but short scripts leave thousands of files.
3. **In-memory counters flushed to SQLite (chosen).** Cheap calls, safe with several
   processes, and SQLite ships with Python.

## Decisions
- An assumption is identified by file + claim, so it survives moving to another line.
- Counters are flushed on the first break of each claim, about every 5 seconds while
  calls keep coming, and at exit. A hard kill can lose the last few seconds.
- If the database cannot be written, counts stay in memory and are retried.
- Only a lambda is called; any other value is judged by truthiness. Otherwise
  `farzet("handler is set", handler)` would run the handler.
- Of an exception only the type name is stored, since messages often contain data.
- `example=` is ignored unless enabled, and is never printed by `farzet context`.
  Example values may come from strangers, so feeding them to an agent
  automatically would open a prompt-injection path.
- `farzet init` writes the Claude Code hook to `settings.local.json`, because the
  command contains this machine's Python path.

## Added in 0.2

- **Export and import instead of a service.** A summary is one JSON file, so it travels
  by ssh, CI artifact or volume, and needs no account. Each copy of a project has a
  random id; importing replaces what came from that id, since counts are cumulative.
- **An import is untrusted input.** Types are checked, text is reduced to one bounded
  line, and the id must be plain hex because it becomes a file name.
- **JavaScript writes the same JSON format**, to `.farzet/js.json` under a lock.
  Node's built-in SQLite is still missing or experimental in some supported versions,
  and a native dependency would cost more than it gives.
- **The JavaScript command cannot read the SQLite file**, so in mixed projects the
  Python command is the one that shows everything.
- **Only inline functions are called in JavaScript** (those without a name), for the
  same reason only lambdas are called in Python.
- **A promise counts as a failed check.** It is always truthy, so accepting it would
  report every async check as holding.
- **The project root is the git repository**, then the nearest package. A monorepo has
  one record that way, and an agent started at the top sees all of it.

## Added in 0.3

[Part 4 of the experiment](experiment/README.md) showed the main weakness: six programs
had the same bug, and farzet was silent because no agent had written the guess down.

- **`watch()` learns instead of asking.** The first run is the baseline, because it
  stands for what the author could see. That needs no declaration and no threshold to
  tune, and it is wrong only when the first run already holds odd rows.
- **Counts, not rules, are stored.** A server that saw mixed rows from its first day has
  nothing to report by itself. Its counts, once imported, are compared with the first
  rows seen on the developer's machine, which is the comparison that matters.
- **Few kinds of difference.** No ranges, averages or distributions: more data always
  widens a range, and a report full of noise is a report nobody reads. For the same
  reason a new value counts only if the field had few values, each seen five times on
  average, and for numbers only if there was exactly one. Differences of one sort share a
  line, since a table with 79 columns once gave 83 of them.
- **No values in the report.** Only field names from the baseline and counts are shown.
  Rows come from strangers, and the report goes into an agent's prompt.
- **`farzet clear ID` accepts** what a watch saw. Forgetting it would raise the same
  report again on the next run.
- **The guide asks questions** about the rows before it asks for claims, since agents
  recorded only guesses they had already noticed.
