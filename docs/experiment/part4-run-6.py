import csv
import sys


def main():
    if len(sys.argv) != 2:
        sys.stderr.write("usage: daily.py EARTHQUAKES.csv\n")
        return 2

    # date -> [count, magnitude sum, largest magnitude]
    days = {}
    with open(sys.argv[1], newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            mag_text = (row.get("mag") or "").strip()
            time_text = (row.get("time") or "").strip()
            if not mag_text or len(time_text) < 10:
                continue  # no magnitude or no timestamp: nothing to count
            # USGS timestamps are UTC ISO 8601 ("2026-12-29T12:47:15.140Z");
            # the date is the part before "T".
            day = time_text[:10]
            mag = float(mag_text)
            entry = days.get(day)
            if entry is None:
                days[day] = [1, mag, mag]
            else:
                entry[0] += 1
                entry[1] += mag
                if mag > entry[2]:
                    entry[2] = mag

    out = sys.stdout
    for day in sorted(days):
        count, total, largest = days[day]
        out.write("%s\t%d\t%.2f\t%s\n" % (day, count, total / count, repr(largest)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
