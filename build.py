#!/usr/bin/env python3
"""Merge the per-vendor part lists into one database, in three formats.

Reads every vendors/<vendor>/devices.csv and writes, into build/:

  database.csv       one header, then all parts, sorted by vendor and part number
  database.json      the same parts as an array of objects, one field per column
  database.cborbin   the same array as database.json, encoded as CBOR (RFC 8949)

In the JSON and CBOR files, number columns (sizes, counts, voltages, timings) are
numbers, empty cells (not known) are null, cells marked "n/a" (the column doesn't apply
to the part) are the string "n/a", and every other column is a string. t_r_us holds one
read time ("25") or the read times with on-chip ECC disabled and enabled ("25;60",
";280" when only one is stated); in JSON and CBOR a pair is an array [off, on], with
null for a side not stated. See docs/database_structure.md. Needs only
Python 3 (standard library) and this repository.

Checks, and stops with an error if any fails:
  - every devices.csv has the same header;
  - every row's `vendor` matches the folder it is in;
  - no part number appears twice for the same vendor;
  - every value of a number column is a number (t_r_us: a number or a pair "off;on"),
    or "n/a";
  - vendor, device_name and interface are never "n/a".

  python3 build.py                 write build/database.{csv,json,cborbin}
  python3 build.py -o other/dir    write them somewhere else
"""
import argparse
import csv
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Columns whose values are numbers. onfi_version ("1.0", "2.1") is a version label, kept
# as a string.
NUMBER_COLUMNS = {
    "vcc_min_v", "vcc_max_v", "vccq_min_v", "vccq_max_v", "page_size_b", "oob_size_b",
    "pages_per_block", "block_count", "planes_per_lun", "luns_per_ce", "ce_count",
    "total_size_b", "total_size_with_oob_b", "onfi_timing_mode", "t_rc_ns", "t_wc_ns",
    "t_r_us", "t_prog_us", "t_bers_ms", "spi_max_clock_mhz",
}


def read_vendor_files():
    """(header, rows) from vendors/*/devices.csv, checked and sorted."""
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
    return header, rows, len(files)


# Columns that may hold a pair "a;b" instead of one number: t_r_us, the read time with
# on-chip ECC disabled;enabled.
PAIR_COLUMNS = {"t_r_us"}
NA = "n/a"                      # the column doesn't apply to the part
NEVER_NA = {"vendor", "device_name", "interface"}


def number(text):
    x = float(text)
    return int(x) if x.is_integer() and "." not in text else x


def as_objects(header, rows):
    """One dict per part: numbers for number columns, None for empty cells, "n/a" for
    columns that don't apply."""
    out, errors = [], []
    for row in rows:
        obj = {}
        for col, val in zip(header, row):
            if val == "":
                obj[col] = None
            elif val == NA:
                if col in NEVER_NA:
                    errors.append(f"{row[1]}: {col} can't be {NA}")
                    continue
                obj[col] = NA
            elif col in PAIR_COLUMNS and ";" in val:
                sides = val.split(";")
                try:
                    pair = [None if x.strip() == "" else number(x.strip()) for x in sides]
                except ValueError:
                    pair = []
                if len(pair) != 2 or pair == [None, None]:
                    errors.append(f"{row[1]}: {col} = {val!r} is not a number or a pair off;on")
                    continue
                obj[col] = pair
            elif col in NUMBER_COLUMNS:
                try:
                    x = float(val)
                except ValueError:
                    errors.append(f"{row[1]}: {col} = {val!r} is not a number")
                    continue
                obj[col] = int(x) if x.is_integer() and "." not in val else x
            else:
                obj[col] = val
        out.append(obj)
    if errors:
        sys.exit("\n".join(errors))
    return out


# ---------------------------------------------------------------- CBOR (RFC 8949)
def _head(major, n):
    """Initial byte and argument, in the shortest form."""
    if n < 24:
        return bytes([major << 5 | n])
    for ai, fmt in ((24, ">B"), (25, ">H"), (26, ">I"), (27, ">Q")):
        if n < 1 << (8 * struct.calcsize(fmt)):
            return bytes([major << 5 | ai]) + struct.pack(fmt, n)
    raise ValueError("integer too large for CBOR")


def cbor(value):
    """Encode None, bool, int, float, str, list and dict (string keys) as CBOR. Floats
    are written as 64-bit (major type 7, additional info 27)."""
    if value is None:
        return b"\xf6"
    if value is True:
        return b"\xf5"
    if value is False:
        return b"\xf4"
    if isinstance(value, int):
        return _head(0, value) if value >= 0 else _head(1, -1 - value)
    if isinstance(value, float):
        return b"\xfb" + struct.pack(">d", value)
    if isinstance(value, str):
        b = value.encode("utf-8")
        return _head(3, len(b)) + b
    if isinstance(value, list):
        return _head(4, len(value)) + b"".join(cbor(v) for v in value)
    if isinstance(value, dict):
        return _head(5, len(value)) + b"".join(cbor(k) + cbor(v) for k, v in value.items())
    raise TypeError(f"cannot encode {type(value).__name__} as CBOR")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("-o", "--output-dir", type=Path, default=ROOT / "build")
    out = ap.parse_args().output_dir

    header, rows, nvendors = read_vendor_files()
    objects = as_objects(header, rows)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "database.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    with open(out / "database.json", "w", encoding="utf-8") as fh:
        json.dump(objects, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    (out / "database.cborbin").write_bytes(cbor(objects))
    print(f"Wrote {out}/database.csv, database.json, database.cborbin: "
          f"{len(rows)} parts from {nvendors} vendors")


if __name__ == "__main__":
    main()
