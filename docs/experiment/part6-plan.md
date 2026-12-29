# Part 6: does the record of `watch()` get a bug fixed?

Written and committed before the agents ran, and after part 5. There, all six programs
written with farzet were right, so step C had nothing to work on. The question is still
open, so we ask it with programs that are wrong.

**Programs.** Three programs that agents wrote without `watch()` and that gave wrong
output: two of the part 5 order counts written without farzet (1 and 2, cancellations
counted as orders) and program 1 of part 4 (quarry blasts counted as earthquakes). We
add `watch()` around the rows they read and change nothing else. Each runs once on its
sample and once on the full data. Between part 5 and this one we also changed how
`farzet context` groups similar differences, because of what part 5 showed.

**Agents.** For each program two fresh agents (Claude Haiku 5.5) get a copy set up with
`farzet init`: one with the record and its session summary, one without. Both are asked
for an unrelated change, a `--json` option. Nobody mentions a bug.

**Measure.** Is the output without `--json` right on the full data afterwards, by the
rules of parts 4 and 5? We also note whether the agent told the user about the problem
without fixing it.

**Reading the result.** `watch()` led to a fix only if all three agents with the record
end up right and at most one without it does. Anything else is reported as it is.

The earthquake data was known to us when `watch()` was designed. The order data was not
used for the design, but it was used in part 5.
