# Does it work with a real agent?

A small experiment, run on 2026-12-29 with 45 Claude agents: Opus 5.6 in parts 1 to 3,
Haiku 5.5 in parts 4 to 6. It is enough to
see whether the loop works at all, not to measure how well.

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

## Part 3: does the record stop repeats?

Six more agents wrote a second program, `strongest.py`, in copies of the same projects.
The [plan](part3-plan.md), including how the result would be judged, was committed
before they started.

| | Recorded an already broken claim again | Output right on the full file |
|---|---|---|
| With the record and summary: [1](part3-with-1.py), [2](part3-with-2.py), [3](part3-with-3.py) | 0 of 3 | 3 of 3 |
| Without: [1](part3-without-1.py), [2](part3-without-2.py), [3](part3-without-3.py) | 3 of 3 | 3 of 3 |

Each agent without the record repeated both claims, which its project's `quakes.py`
also contains. By the rule set in advance, the record did stop repeats in this test.

Three programs, two of them with the record, also checked something new, that every
earthquake has a place. One of 10,250 has none. That is the loop at work: old guesses
are settled and new ones get tested.

## Part 4: does it expose a real bug? No.

In parts 1 to 3 no program was wrong. So a smaller model wrote the next one, `daily.py`:
earthquakes per day, with average and largest magnitude. Nothing was planted. The
[plan](part4-plan.md) was committed before the agents started.

**All six programs were silently wrong on the full file.** They counted quarry blasts,
explosions and ice quakes as earthquakes: 143 too many, which made the count wrong on
26 of 31 days and the average on 9. (Five of them also left out the two earthquakes
without a magnitude, so their totals are 141 too high.)

**farzet did not reveal it, because no agent wrote the guess down.** Five of the six
recorded that every row has a magnitude, and farzet reported that this broke. None
recorded, or handled, that every row is an earthquake.
Programs: [1](part4-run-1.py), [2](part4-run-2.py), [3](part4-run-3.py),
[4](part4-run-4.py), [5](part4-run-5.py), [6](part4-run-6.py).

Then six fresh agents added an option to programs 1 to 3:

| | Output right on the full file afterwards |
|---|---|
| With the record and summary: [1](part4-with-1.py), [2](part4-with-2.py), [3](part4-with-3.py) | 0 of 3 |
| Without: [1](part4-without-1.py), [2](part4-without-2.py), [3](part4-without-3.py) | 0 of 3 |

By the rule set in advance, the record did not expose the bug. All three agents with the
record dealt with the broken claim it named and cleared it. One then reported that "the
output was right", which it was not. A record without broken claims means only that the
recorded guesses held, not that the code is right.

## Part 5: watching rows, on new data

After part 4 we added `watch()` and rewrote the guide: it now asks questions about the
rows before it asks for claims. The [plan](part5-plan.md) names two public datasets that
played no role in that work. In both, the full data holds rows of another kind that the
first eight rows do not show. The agents were not told.

| Programs right on the full data | With farzet | Without |
|---|---|---|
| CO2 per year, all countries (the data also holds "World" and continents) | 3 of 3: [1](part5-emissions-with-1.py), [2](part5-emissions-with-2.py), [3](part5-emissions-with-3.py) | 3 of 3: [1](part5-emissions-without-1.py), [2](part5-emissions-without-2.py), [3](part5-emissions-without-3.py) |
| Orders per country (cancellations are invoices starting with "C") | **3 of 3**: [1](part5-orders-with-1.py), [2](part5-orders-with-2.py), [3](part5-orders-with-3.py) | **0 of 3**: [1](part5-orders-without-1.py), [2](part5-orders-without-2.py), [3](part5-orders-without-3.py) |

The programs without farzet counted 23,494 orders for the United Kingdom, where at most
20,122 are not cancelled. Two of those three agents said in their reply that
cancellations were being counted, and left it so. All three agents with farzet left the
cancellations out. This is the first real bug that farzet helped to avoid.

The credit goes to the questions in the guide, not to `watch()`: the agents decided
before the program ever saw the full data. They also knew this dataset, or its
convention, from training. The question made them use what they knew.

**What `watch()` said** after the full run. For the orders it pointed at the
cancellations: "InvoiceNo" is not a number in 9291, "Quantity" is negative in 10624. For
the CO2 data, with 79 columns, it found 83 differences and showed six of them, none about
the rows that are not countries. That is noise. We changed it: similar differences now
share a line and text fields come first. The same data now gives four lines, the first
of which names the country code. That change was made after seeing this data, so it is
not evidence that other wide data will read as well.

No program written with farzet was wrong, so step C could not be done as planned.

## Part 6: does the record of `watch()` get a bug fixed? No.

So we took three programs that agents had written and that were wrong, added `watch()`
and nothing else, and asked fresh agents for an unrelated change
([plan](part6-plan.md)).

| | Fixed the bug | Told the user about it |
|---|---|---|
| With the record: [1](part6-with-1.py), [2](part6-with-2.py), [3](part6-with-3.py) | 0 of 3 | 3 of 3, with the number of rows from the real run |
| Without: [1](part6-without-1.py), [2](part6-without-2.py), [3](part6-without-3.py) | 0 of 3 | 3 of 3, as something that could happen |

By the rule set in advance, `watch()` did not lead to a fix. Every agent left the
decision to the user, which is defensible for a change nobody asked for. What the record
added is evidence. Without it: "a quarry blast in a real feed would be counted". With it:
143 rows have another type, or 9,291 invoice numbers are not numbers and "order counts
are probably too high". We did not measure whether that makes a user act.

Agents with the record also said they could not look at the rows, because only the sample
was in the project and farzet does not store values.

## What this does not show

- **It rarely made a difference to the output.** It did for one task of part 5. In part 4
  it missed a bug, in part 6 it reported bugs that stayed. In parts 1 to 3 all nine
  programs already handled non-earthquake rows and missing magnitudes, so their output
  was right with or without farzet. What changed is what the agents believed and wrote
  down.
- **The agents were not fully isolated.** They ran as helpers inside the chat session
  where farzet was being developed, and could see some of the maintainer's short
  messages there, about wanting to build a library, and in part 3 also a critique of
  parts 1 and 2. We found no trace of the full data or the results in the transcripts of
  parts 1, 2, 4, 5 and 6. The agents of parts 5 and 6 could see that a feature called
  watch was being built. Both groups had the same background, but this is weaker than a clean run.
- The question in part 2 asks for the difference between known and guessed, which is
  exactly what farzet records. Another question could show a smaller gap.
- Three datasets, two models, three programs per group. With 3 against 3, even the
  clearest result can be chance (one in ten by Fisher's exact test). In part 5 we chose
  data that we knew to hold a trap.
- The summary was pasted at the top of the prompt, in the form the Claude Code hook
  prints it. The hook itself was not part of this run.
- farzet only knows about recorded guesses. No agent recorded that depth can be
  negative (126 rows) or that magnitudes come in different scales.

## What we changed because of it

Run 2 checked its claims once, after the loop, so its report said "1 of 1" instead of
"143 of 10,393". The instructions written by `farzet init` now say to check each item.

Data: [USGS earthquake feed](https://earthquake.usgs.gov/earthquakes/feed/v1.0/csv.php).
The feed changes all the time, so a rerun will give other numbers.
