# farzet

**Your coding agent guesses. farzet checks the guesses while your code runs, and tells the agent which ones were wrong.**

[![tests](https://github.com/kocakmhmt/farzet/actions/workflows/test.yml/badge.svg)](https://github.com/kocakmhmt/farzet/actions/workflows/test.yml) · Python 3.9+ · no dependencies · [Türkçe](README.tr.md)

![farzet demo](docs/demo.svg)

An agent writes `user.email.lower()` because surely every user has an email. The
tests pass. Three weeks later a user signs up by phone, and nobody remembers that
this was ever a guess.

With farzet the guess is part of the code:

```python
from farzet import farzet

farzet("every user has an email", user.email is not None,
       because="the signup form requires it")
```

It never raises. It counts. The next time an agent opens the project, it is told:

```
farzet: 1 assumption in this code turned out to be wrong:
- "every user has an email" broken 9 of 412 checks, at app.py:48 in sign_up (id 4e9e207d)
```

*Farzet* is Turkish for "assume".

## Try it

```bash
pip install git+https://github.com/kocakmhmt/farzet
farzet demo
```

## Set up a project

```bash
farzet init
```

This teaches your coding agent when and how to record an assumption. It writes:

| File | For |
|---|---|
| `.claude/skills/farzet/SKILL.md` | Claude Code |
| `.claude/settings.local.json` | a Claude Code hook that reports broken assumptions when a session starts |
| `AGENTS.md` | agents that read this file |

Existing content is kept, and running it again is safe. Agents without a hook can
run `farzet context` themselves.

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

`assume` is the same function under an English name.

| Command | |
|---|---|
| `farzet report` | every assumption, broken ones first (`--broken`, `--json`) |
| `farzet report --fail` | exit with 1 if any is broken, for CI |
| `farzet context` | the short summary for agents, silent when all is well |
| `farzet clear ID` | forget one after fixing it (`--gone`, `--all`) |

| Setting | |
|---|---|
| `FARZET_STRICT=1` | raise `AssumptionBroken`; useful in tests |
| `FARZET_EXAMPLES=1` | keep the last 3 `example=` values of broken assumptions |
| `FARZET_DIR=path` | store data here instead of `.farzet/` in the project |
| `FARZET_OFF=1` | record nothing; checks still return their answer |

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

It is a small test with real limits, and it did not catch a bug: every program gave the
right output either way. [Method, results and caveats](docs/experiment/README.md).

## Good to know

- **Where data goes.** Into a SQLite file in `.farzet/`, which ignores itself in
  git. Nothing is sent anywhere. It also does not travel: another clone,
  git worktree, container or server has its own record. Run `farzet report` there, copy
  the folder over, or point `FARZET_DIR` of several worktrees at one folder.
- **What is stored.** Claims, reasons, code locations, counts and times. Values are
  stored only if you turn on examples, and `farzet context` never shows them to an
  agent: text typed by a stranger should not become an instruction.
- **When it is written.** On the first break of each claim, about every 5 seconds
  while calls keep coming, and at exit. A hard kill can lose the last few seconds.
- **Cost.** About 1 µs per call on an Apple laptop. Fine almost everywhere, but
  keep it out of tight numeric loops.
- **What it is not.** Not input validation and not a security check. And it only
  knows about guesses that someone wrote down.

## Related work

[assumejs](https://github.com/analog-nico/assumejs) brought non-fatal assumptions to
Node.js years ago. [aakit](https://github.com/abhixhek/aakit) studies the assumptions
in agent transcripts. farzet connects the two ends: the agent writes the assumption,
the running program tests it, and the agent hears back.

## Contributing

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

The reasoning behind the design is in [docs/design.md](docs/design.md). MIT licensed.
