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

## Non-goals (v0.1)
Hosted dashboard, alerting, languages other than Python, finding assumptions automatically.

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
