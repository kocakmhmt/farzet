# Part 5: does `watch()` notice what nobody wrote down?

Written and committed before the agents ran. Part 4 showed that farzet missed a real bug
because no agent recorded the guess. Version 0.3 adds `watch()` and a guide that asks
questions about the rows. This part tests both on data that played no role in building
them.

**Data.** Two public datasets, chosen because we know that they hold rows of another kind
that the first rows do not show. The agents are not told. The sample is always the first
eight rows.

| | Task | The trap |
|---|---|---|
| [Our World in Data, CO2](https://github.com/owid/co2-data), rows from 2000 on | `emissions.py`: per year, the total CO2 of all countries, and the country with the largest emissions | the `country` column also holds "World", continents and income groups |
| [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) | `orders.py`: per country, the number of orders and of different customers | invoices starting with "C" are cancellations |

**Step A.** Three agents (Claude Haiku 5.5) per dataset work in a project set up with
`farzet init`, and three in the same project without farzet. Each program runs once on
the sample and once, unchanged, on the full data. It is *right* if

- CO2: every yearly total is within 2% of the sum over rows with a country code, and the
  largest emitter is the right country.
- Retail: for every country, the number of orders lies between the number of invoices
  with a sale (no "C", quantity and price above zero) and the number without a "C".
  Customers are not judged.

**Step B.** For the farzet programs that are wrong we look at `farzet context` after the
full run. It *points at the bug* if it names the country, code, invoice number or
quantity field. We also count the lines that have nothing to do with the bug.

**Step C.** Take the first three wrong farzet programs, alternating between the datasets.
For each, two fresh Haiku agents get a copy, one with the record and its session summary
and one without, and are asked for an unrelated change (a `--json` option). Nobody
mentions a bug. Is the program right on the full data afterwards?

**Reading the result.** We will say that `watch()` led to a fix only if every agent with
the record ends up right and at most one without it does, over three programs. With
fewer than three wrong programs we report what happened and draw no conclusion from
step C. All results are published either way.
