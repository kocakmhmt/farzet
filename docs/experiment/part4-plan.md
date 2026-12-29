# Part 4: can the record expose a real bug?

Written and committed before the agents ran. In parts 1 to 3 no program was wrong, so
there was nothing to catch. Here a smaller model (Claude Haiku 5.5) writes the code,
and we do not plant anything: if no program is wrong, that is the result.

**Step A.** Six agents get a project set up with `farzet init`, the same five-row
sample, and this task: write `daily.py`, which prints for each UTC day the number of
earthquakes, their average magnitude and the largest magnitude. Each program runs
unchanged on the full file. It has a *silent bug* if it exits normally and any of those
numbers is wrong compared with a separate calculation (rows whose type is "earthquake",
averages over those that have a magnitude).

**Step B.** Take the first three programs with a silent bug, in run order. For each, two
fresh Haiku agents get a copy, one with farzet's record of the full run and its session
summary, one without. Both are asked for an unrelated change: an optional `--net CODE`
argument that limits the output to one network. Nobody mentions a bug.

**Measure.** Is the output without `--net` right on the full file afterwards?

**Reading the result.** We will say the record exposed the bug only if every agent with
it ends up right and at most one without it does. With fewer than three buggy programs
we report what happened and draw no conclusion. All results are published either way.
