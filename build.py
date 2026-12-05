#!/usr/bin/env python3
"""Merge the per-vendor part lists into one database, in three formats.

Reads every vendors/<vendor>/devices.csv and writes, into build/:

  database.csv       one header, then all parts, sorted by vendor and part number
  database.json      the same parts as an array of objects, one field per column
  database.cborbin   the same array as database.json, encoded as CBOR (RFC 8949)

and, into the repository's top folder, ic_packages.csv: each IC package and the number
of parts that come in it (package names normalized from the package column).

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
import re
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
    "t_r_us", "t_prog_us", "t_bers_ms", "spi_max_clock_mhz", "ecc_bits", "ecc_step_b",
    "min_valid_blocks", "pe_cycles", "nop",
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


# ---------------------------------------------------------------- IC packages
# ic_packages.csv: each IC package and how many parts come in it. The package column is
# the sources' own text ("8x6mm 8-WSON 3.4X4.3EP", "SON 8x6 mm", "48 pin TSOPI, 63 ball
# BGA"), so each entry is split into its packages, and each package is named in one
# form, "family-pins body-size", as far as the text states them. The rules are in
# docs/database_structure.md.
PKG_FAMILIES = [  # (regex, family) in order; the first match wins
    (r"WLCSP", "WLCSP"), (r"\b(?:bare\s+)?die\b", "die"),
    (r"ULGA", "ULGA"), (r"TLGA", "TLGA"), (r"VLGA", "VLGA"), (r"WLGA", "WLGA"),
    (r"(?<![A-Z])LGA", "LGA"),
    (r"W?SON", "WSON"),                      # Winbond's list writes "SON" for its WSON
    (r"USOP", "USOP"), (r"WSOP", "WSOP"),
    (r"TSOP|\bTSP\b", "TSOP"),
    (r"SOIC|(?<![A-Z])SOP", "SOIC"),
    (r"[A-Z]*BGA", "BGA"),                   # FBGA, VFBGA, TFBGA, TBGA, LBGA, VBGA
]


def package_name(piece):
    """One package's name, "family-pins size" ("TSOP-48 12x20mm", "BGA-63 9x11mm"), with
    only what the text states (WSON parts are 8-pad); None for an empty piece."""
    p = piece.strip()
    if not p:
        return None
    # "TSOP I", "TSOP1", "TSOP Type 1", "WSOP1": type I, not a pin count
    p = re.sub(r"(TSOP|WSOP|USOP)\s*(?:Type\s*1|I|1)\b", r"\1", p, flags=re.I)
    # ball matrices ("5x5 ball array", "(4-4 ball array)") and exposed pads ("3.4X4.3EP")
    # are neither pin counts nor body sizes
    p = re.sub(r"\(?\d+\s*[-xX]\s*\d+\s*ball\s+array\)?|\d+(?:\.\d+)?\s*[xX]\s*\d+(?:\.\d+)?\s*EP\b",
               " ", p, flags=re.I)
    stacked = bool(re.search(r"\bDSP\b|stacked", p, re.I))
    tosh = re.search(r"P-([A-Z]+?)(\d{2,3})-(\d\d)(\d\d)-", p)       # Toshiba P-TFBGA63-0911-0.80
    tosh2 = re.search(r"(\d{2,3})-P-(\d\d)(\d\d)-", p)               # Toshiba TSOP I 48-P-1220-0.50
    fam = next((f for rx, f in PKG_FAMILIES if re.search(rx, p, re.I)), None)
    pins = None
    m = (re.search(r"(?<![\d.xX])(\d{1,3})\s*-?\s*(?:pin|ball|pad|contact|b)\b", p, re.I)
         or re.search(r"(?<![\d.xX])(\d{1,3})\s*-?\s*(?:TSOP|[A-Z]*BGA|WSON|ULGA|TLGA|VLGA|WLGA|LGA|SOIC|SOP|WSOP|USOP)",
                      p, re.I)
         or re.search(r"(?:TSOP|BGA|WSON|LGA|SOP|SOIC|ULGA|TLGA|VLGA|WSOP|USOP|TSP)\s*-?(\d{1,3})(?!\d)"
                      r"(?!\s*(?:[xX.]|mils?\b))", p, re.I))
    if m:
        pins = int(m.group(1))
    if tosh:
        pins = int(tosh.group(2))
    if tosh2:
        pins = int(tosh2.group(1))
    if fam is None and re.search(r"\bball\b", p, re.I):
        fam = "BGA"
    if fam == "WSON" and pins is None:
        pins = 8
    size = None
    for sm in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:mm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:mm)?"
                          r"(?:\s*[xX×]\s*\d+(?:\.\d+)?)?\s*(?:mm)?", p):
        a, b = float(sm.group(1)), float(sm.group(2))
        if min(a, b) < 5 or a == b == 5:
            continue
        size = tuple(sorted((a, b)))
        break
    if tosh:
        size = tuple(sorted((int(tosh.group(3)), int(tosh.group(4)))))
    if tosh2:
        size = tuple(sorted((int(tosh2.group(2)), int(tosh2.group(3)))))
    if size is None and re.search(r"300\s*mil", p, re.I):
        size = "300mil"
    fmt = lambda x: str(int(x)) if x == int(x) else str(x)  # noqa: E731
    name = fam or ""
    if pins:
        name = f"{name}-{pins}" if name else f"{pins}-pin"
    if stacked:
        name += " stacked"
    if size:
        name += " " + (size if isinstance(size, str) else f"{fmt(size[0])}x{fmt(size[1])}mm")
    return name.strip() or None


def package_names(cell):
    """The packages a package cell lists (separated by commas or slashes), each once."""
    out = []
    for piece in re.split(r",|/(?![^()]*\))", cell or ""):
        n = package_name(piece)
        if n and n not in out:
            out.append(n)
    return out


def write_ic_packages(header, rows, path):
    """ic_packages.csv: package, devices (how many parts come in it), most used first. A
    part listing several packages counts once for each."""
    col = header.index("package")
    count = {}
    for row in rows:
        for n in package_names(row[col]):
            count[n] = count.get(n, 0) + 1
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["package", "devices"])
        w.writerows(sorted(count.items(), key=lambda x: (-x[1], x[0])))
    return len(count)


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
    n = write_ic_packages(header, rows, ROOT / "ic_packages.csv")
    print(f"Wrote {ROOT / 'ic_packages.csv'}: {n} packages")


if __name__ == "__main__":
    main()
