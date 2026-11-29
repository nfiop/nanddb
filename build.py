#!/usr/bin/env python3
"""Merge the per-vendor part lists into one CSV.

Reads every vendors/<vendor>/devices.csv and writes build/database.csv: one header,
then all parts, sorted by vendor and part number. Needs only Python 3 (standard
library) and this repository.

Checks, and stops with an error if any fails:
  - every devices.csv has the same header;
  - every row's `vendor` matches the folder it is in;
  - no part number appears twice for the same vendor.

  python3 build.py                     write build/database.csv
  python3 build.py -o other/path.csv   write somewhere else
"""
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("-o", "--output", type=Path, default=ROOT / "build" / "database.csv")
    out = ap.parse_args().output

    files = sorted((ROOT / "vendors").glob("*/devices.csv"), key=lambda p: p.parent.name.lower())
    if not files:
        sys.exit("no vendors/*/devices.csv found")
    header, rows, seen, errors = None, [], set(), []
    for f in files:
        with open(f, encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            h = next(reader)
            if header is None:
                header = h
            elif h != header:
                errors.append(f"{f.relative_to(ROOT)}: header differs from the other files")
                continue
            vi, pi = header.index("vendor"), header.index("device_name")
            for n, row in enumerate(reader, start=2):
                if row[vi] != f.parent.name:
                    errors.append(f"{f.relative_to(ROOT)}:{n}: vendor {row[vi]!r} in the folder of {f.parent.name!r}")
                k = (row[vi], "".join(c for c in row[pi].upper() if c.isalnum()))
                if k in seen:
                    errors.append(f"{f.relative_to(ROOT)}:{n}: {row[pi]} is listed twice")
                seen.add(k)
                rows.append(row)
    if errors:
        sys.exit("\n".join(errors))

    rows.sort(key=lambda r: (r[vi].lower(), r[pi]))
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"Wrote {out}: {len(rows)} parts from {len(files)} vendors")


if __name__ == "__main__":
    main()
