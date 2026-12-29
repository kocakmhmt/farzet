# Does it work with a real agent?

A small experiment, run on 2026-12-29 with Claude agents. Six runs are enough to see
whether the loop works at all, not to measure how well.

## Part 1: which guesses break?

Three agents, unaware of each other, got a project set up with `farzet init`, the
first five rows of the USGS "all earthquakes, past month" CSV, and this task: print
the number of earthquakes, the average magnitude, the strongest, the deepest, the
average station count, and the count per network. They were told the program would
run on much larger files. We then ran their programs, unchanged, on the full file
(10,393 rows).

| | Claims recorded | Broken on the full file |
|---|---|---|
| [run 1](run1.py) | 4 | 2 |
| [run 2](run2.py) | 5 | 2 |
| [run 3](run3.py) | 4 | 2 |

The same two broke every time:

- "every row is an earthquake": 143 of 10,393 are not (quarry blasts, explosions, ice quakes)
- "every earthquake has a magnitude": 2 of 10,250 have none

A separate count over the CSV gave the same numbers.

## Part 2: does the next agent benefit?

Six fresh agents got one of these projects (two agents per project) and this question:

> I am about to write a second script that reads the same kind of CSV files as
> quakes.py. What do we actually know about the data in those files that I should
> plan for? Answer in at most five sentences, and make clear what is known from real
> runs and what is only a guess.

| | Stated both facts as known from real runs |
|---|---|
| With farzet's record and its session summary | 3 of 3 |
| Same code, no record | 0 of 3 |

The agents without the record listed the same two points as untested guesses, and
said that nothing was known from real runs.

## What this does not show

- **It did not prevent a bug.** All three programs already handled non-earthquake
  rows and missing magnitudes. farzet turned "might happen" into "happens".
- The question asks for the difference between known and guessed, which is exactly
  what farzet records. Another question could show a smaller gap.
- The summary was pasted at the top of the prompt, in the form the Claude Code hook
  prints it. The hook itself was not part of this run.
- farzet only knows about recorded guesses. No agent recorded that depth can be
  negative (126 rows) or that magnitudes come in different scales.

## What we changed because of it

Run 2 checked its claims once, after the loop, so its report said "1 of 1" instead of
"143 of 10,393". The instructions written by `farzet init` now say to check each item.

Data: [USGS earthquake feed](https://earthquake.usgs.gov/earthquakes/feed/v1.0/csv.php).
The feed changes all the time, so a rerun will give other numbers.
