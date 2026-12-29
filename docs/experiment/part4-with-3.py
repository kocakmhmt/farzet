"""Print per-UTC-day earthquake statistics from a USGS earthquake CSV.

Usage: python daily.py [--net CODE] PATH_TO_CSV

--net CODE limits the output to events whose "net" column equals CODE (e.g. nc, ci).

Output: one line per UTC day, oldest first, tab-separated:
    YYYY-MM-DD <TAB> count <TAB> average magnitude (2 dp) <TAB> largest magnitude (2 dp)
No header line. Rows without a usable magnitude are skipped (counted on stderr).
"""

import csv
import sys

from farzet import farzet


USAGE = "usage: daily.py [--net CODE] PATH_TO_CSV\n"


def parse_args(argv):
    """Return (path, net) or None if the arguments are invalid."""
    net = None
    positional = []
    args = list(argv[1:])
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--net":
            if i + 1 >= len(args):
                return None
            net = args[i + 1].strip()
            i += 2
        elif arg.startswith("--net="):
            net = arg[len("--net="):].strip()
            i += 1
        else:
            positional.append(arg)
            i += 1
    if len(positional) != 1 or (net is not None and net == ""):
        return None
    return positional[0], net


def main(argv):
    parsed = parse_args(argv)
    if parsed is None:
        sys.stderr.write(USAGE)
        return 2
    path, net = parsed

    # day -> [count, magnitude sum, magnitude max]; one pass, constant memory per day.
    days = {}
    skipped = 0

    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            time_str = (row.get("time") or "").strip()
            mag_str = (row.get("mag") or "").strip()

            # Guess about the outside data: USGS times are UTC ("...Z").
            farzet("every earthquake time is UTC with a trailing Z",
                   time_str.endswith("Z"),
                   because="USGS feeds write times in UTC")

            if net is not None and (row.get("net") or "").strip() != net:
                continue

            # Blank magnitudes do occur in USGS data; they are skipped below.
            if mag_str == "":
                skipped += 1
                continue

            try:
                mag = float(mag_str)
            except ValueError:
                skipped += 1
                continue

            day = time_str[:10]  # YYYY-MM-DD, already UTC
            stats = days.get(day)
            if stats is None:
                days[day] = [1, mag, mag]
            else:
                stats[0] += 1
                stats[1] += mag
                if mag > stats[2]:
                    stats[2] = mag

    out = sys.stdout
    for day in sorted(days):
        count, total, largest = days[day]
        out.write("%s\t%d\t%.2f\t%.2f\n" % (day, count, total / count, largest))

    if skipped:
        sys.stderr.write("skipped %d row(s) without a usable magnitude\n" % skipped)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
