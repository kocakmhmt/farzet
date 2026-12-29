# Part 3: does the record stop an agent from repeating a broken guess?

Written and committed before the agents ran.

**Setup.** The three projects from part 1, each in two copies: with farzet's record
of the full run plus its session summary at the top of the prompt, and without both.
Same code, same instructions, same five-row sample. One fresh agent per copy, six in all.

**Task.** Write `strongest.py`: for each network, print the number of earthquakes,
the average magnitude, and the strongest earthquake (magnitude and place).

**Main measure.** Run unchanged on the full file, does `strongest.py` again record one
of the two claims that had already broken, in any wording: that every row is an
earthquake, or that every earthquake has a magnitude?

**Second measure.** Are the per-network numbers right on the full file, compared with
a separate calculation?

**Reading the result.** We will say the record stops repeats only if no agent with it
repeats a claim and at least two of three without it do. Anything else counts as not
shown. All six results are published either way.
