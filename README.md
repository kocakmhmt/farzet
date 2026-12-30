# farzet

**Your coding agent guesses. farzet checks the guesses while your code runs, and tells the agent which ones were wrong.**

[![tests](https://github.com/kocakmhmt/farzet/actions/workflows/test.yml/badge.svg)](https://github.com/kocakmhmt/farzet/actions/workflows/test.yml) · Python 3.9+ · Node.js 22+ · no dependencies · [Türkçe](https://github.com/kocakmhmt/farzet/blob/main/README.tr.md)

![farzet demo](https://raw.githubusercontent.com/kocakmhmt/farzet/main/docs/demo.svg)

An agent writes `user.email.lower()` because surely every user has an email. The
tests pass. Three weeks later a user signs up by phone, and nobody remembers that
this was ever a guess.

With farzet the guess is part of the code:

```python
from farzet import farzet

farzet("every user has an email", user.email is not None,
       because="the signup form requires it")
```

```js
import { farzet } from "@kocakmhmt/farzet";

farzet("every user has an email", user.email != null, {
  because: "the signup form requires it",
});
```

And for the guesses nobody noticed making, watch the rows as they come in:

```python
for row in watch("signups", csv.DictReader(file)):
```

It never raises. It counts. The next time an agent opens the project, it is told:

```
farzet: 1 assumption in this code turned out to be wrong:
- "every user has an email" broken 9 of 412 checks, at app.py:48 in sign_up (id 4e9e207d)
farzet: "signups" read at app.py:61 in main no longer look like the first 20 rows. Of 412 later rows (id 8c1f02aa):
- "country" is empty in 3
- "status" has new values in 17
```

This is not another logger. A log line tells you what happened; farzet tells the next
agent which of its beliefs about your data are false.

*Farzet* is Turkish for "assume".

## Does it work?

We gave three Claude agents five rows of real earthquake data and had them write a
summary program with farzet. On the full file of 10,393 rows, the same two guesses
broke in all three programs, among them "every row is an earthquake" (143 are not).

Then six other agents wrote a second program for the same data. We fixed how to judge
the result before they started:

| | Repeated a guess that had already broken |
|---|---|
| With farzet's record | **0 of 3** |
| Without it | **3 of 3** |

Then a smaller model wrote programs from the first eight rows of data we had not used
before. The full files held rows of another kind:

| Right on the full data | With farzet | Without |
|---|---|---|
| Orders per country (some are cancellations) | **3 of 3** | **0 of 3** |
| CO2 of all countries (some rows are continents) | 3 of 3 | 3 of 3 |

What helped with the orders was the guide that `farzet init` gives the agent, which makes
it ask what each row really is.

**What did not work.** Before `watch()` existed, six programs counted quarry blasts as
earthquakes and farzet was silent, because no agent had written that guess down. With
`watch()` it reports those rows. But when three agents got such a report while working on
something else, all three told the user and none fixed the bug.

These are small tests with real limits. [Method, results and caveats](https://github.com/kocakmhmt/farzet/blob/main/docs/experiment/README.md).

## Try it

Python:

```bash
pip install farzet
farzet demo
```

JavaScript and TypeScript:

```bash
npm install @kocakmhmt/farzet
npx farzet demo
```

## Set up a project

```bash
farzet init        # or: npx farzet init
```

This teaches your coding agent when and how to record an assumption. It writes:

| File | For |
|---|---|
| `.claude/skills/farzet/SKILL.md` | Claude Code |
| `.claude/settings.local.json` | a Claude Code hook that reports broken assumptions when a session starts |
| `AGENTS.md` | Codex, Cursor and other agents that read this file |

Existing content is kept, and running it again is safe. Agents without a hook are told
in `AGENTS.md` to run `farzet context` when they start.

## Using it

`farzet()` returns whether the assumption held, so you can act on it:

```python
if not farzet("every order has a customer", order.customer is not None):
    return
```

If the check itself could raise, pass a lambda. An exception counts as broken:

```python
farzet("totals are never negative", lambda: order["total"] >= 0)
```

In JavaScript, pass an inline arrow function instead: `() => order.total >= 0`. The
check must not be a promise, so await first.

`assume` is the same function under an English name.

### Watching rows

`farzet()` can only check a guess that someone wrote down. `watch()` covers the others.
It passes rows through unchanged and compares them with the first ones it saw:

```python
for order in watch("orders", rows):   # anything you can loop over
watch("orders", order)                # or one dict or object at a time (JS: one object)
```

The first run, up to 100 rows, stands for what the author of the code could know. After
that you hear when a field

- is empty but never was, or is filled but always was empty
- holds something other than a number, or another type
- is negative for the first time
- has a new value, if it had only a few (a type, a status, a currency)
- was not there at all in the first rows

It says which field and how often, never the values. A difference is not always a
mistake: look at the rows, then run `farzet clear ID` to accept them as normal.
`farzet report --fail` ignores differences for that reason.

| Command | |
|---|---|
| `farzet report` | every assumption, broken ones first (`--broken`, `--json`) |
| `farzet report --fail` | exit with 1 if any is broken, for CI |
| `farzet context` | the short summary for agents, silent when all is well |
| `farzet export`, `farzet import` | carry a summary between machines, see below |
| `farzet clear ID` | forget one after fixing it (`--gone`, `--all`) |

| Setting | |
|---|---|
| `FARZET_STRICT=1` | raise `AssumptionBroken`; useful in tests |
| `FARZET_EXAMPLES=1` | keep the last 3 `example=` values of broken assumptions |
| `FARZET_DIR=path` | store data here instead of `.farzet/` in the project |
| `FARZET_OFF=1` | record nothing; checks still return their answer |

## From production to your agent

Guesses usually break on a server, while the agent works on your machine. Write a
summary there, and take it in here:

```bash
farzet export production.json --name production     # on the server
farzet import production.json                       # in your project
```

Or in one step:

```bash
ssh server 'cd /app && farzet export --name production' | farzet import -
```

- Importing again replaces the earlier summary from that machine, so nothing is
  counted twice.
- Example values stay on the server unless you pass `--examples`.
- If the program lives in a subfolder of your project, add `--under backend`.
- Files are matched by their path in the project. Keep `.farzet/` on a volume if your
  containers are replaced often, otherwise the counts go with them.
- After you deploy a fix, run `farzet clear` on the server too. Otherwise the next
  import brings the old break back.
- Import only files you trust: the claims in them are shown to your agent.

## Good to know

- **Where data goes.** Into `.farzet/`, which ignores itself in git. Nothing is sent
  anywhere. It also does not travel on its own: another clone,
  git worktree, container or server has its own record. Use `farzet export` and
  `farzet import`, or point `FARZET_DIR` of several worktrees at one folder.
- **What is stored.** Claims, reasons, code locations, counts and times. For watched
  rows also field names and, for fields with at most 20 different values, short hashes
  of those values. Someone who has the file can test a guess against a hash. Values
  themselves are stored only if you turn on examples, and `farzet context` never shows them to an
  agent: text typed by a stranger should not become an instruction.
- **When it is written.** On the first break of each claim, about every 5 seconds
  while calls keep coming, and at exit. A hard kill can lose the last few seconds.
- **Cost.** About 1 µs per `farzet()` call on an Apple laptop, and about 15 µs
  per row for `watch()` with 22 fields (2.5 µs in Node.js). Fine almost everywhere, but
  keep it out of tight numeric loops.
- **Projects with both languages** share one `.farzet/`. The Python command covers both;
  the JavaScript one covers JavaScript.
- **Compiled TypeScript** is reported at its compiled location, unless you run Node with
  `--enable-source-maps` or let Node run the `.ts` files itself.
- **In browsers and edge runtimes** `farzet()` returns its answer but records nothing,
  because there is no disk. Next.js server code and other bundled servers should keep
  farzet external.
- **What it is not.** Not input validation and not a security check. `watch()`
  does not see repeated rows, wrong units, or values that are merely unlikely, and rows
  that were odd from the start look normal to it.

## Related work

[assumejs](https://github.com/analog-nico/assumejs) brought non-fatal assumptions to
Node.js years ago. [aakit](https://github.com/abhixhek/aakit) studies the assumptions
in agent transcripts. farzet connects the two ends: the agent writes the assumption,
the running program tests it, and the agent hears back.

## Contributing

```bash
PYTHONPATH=src python -m unittest discover -s tests
npm test
```

The reasoning behind the design is in [docs/design.md](https://github.com/kocakmhmt/farzet/blob/main/docs/design.md). MIT licensed.
