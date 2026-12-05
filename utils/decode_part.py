#!/usr/bin/env python3
"""Decode part numbers with the vendors' part-numbering charts.

Most datasheets explain how the part number is built: a few characters for the
density, then the supply voltage, the bus width, the cell type, the number of dies
and so on. The charts are written down as two tables in part_numbers/:

  schemes.csv   one row per numbering scheme: the vendor, a name, a regular expression
                with a named group per field (matched from the start of the part
                number), and the datasheet and page with the chart
  codes.csv     what each field's codes mean: scheme, field, code, then the database
                column and value the code stands for (a code can set several columns)

Besides database columns, codes may give values used only for checking: `density`
(e.g. 4Gb, compared with total_size_b), `vcc_nominal_v` (a nominal supply such as 3.3,
which must lie in the part's Vcc range; nominal voltages are never turned into ranges)
and `dies` (compared with luns_per_ce x ce_count). A `package` code is compared with the
part's package by family, pin count and body size, each where both state it (all
land-grid arrays count as one family, and sizes are compared only in mm). A scheme shared by several vendors
names them all, separated by "|".

  python3 utils/decode_part.py W29N01HVSINA          decode one part number
  python3 utils/decode_part.py --check               compare every part in the database
                                                     with its decoded values (exit 1 on
                                                     a conflict)
  python3 utils/decode_part.py --check --vendor ISSI
  python3 utils/decode_part.py --coverage            parts per vendor that a scheme matches
"""
import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLES = ROOT / "part_numbers"
sys.path.insert(0, str(ROOT))
from build import package_name, package_names  # noqa: E402  (one way of naming packages)
CHECK_ONLY = {"density", "vcc_nominal_v", "dies"}
COLUMNS = {"bus_width", "cell_type", "vcc_min_v", "vcc_max_v", "vccq_min_v", "vccq_max_v",
           "interface", "ce_count", "luns_per_ce", "page_size_b", "pages_per_block", "package"} | CHECK_ONLY


def _read(name):
    with open(TABLES / name, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load():
    """{vendor: [scheme]}; each scheme has its compiled pattern and its codes."""
    schemes = {}
    for s in _read("schemes.csv"):
        key = (s["vendor"], s["scheme"])
        if key in schemes:
            raise SystemExit(f"schemes.csv: {key} is listed twice")
        s["rx"] = re.compile(s["pattern"])
        s["codes"] = {}
        schemes[key] = s
    for c in _read("codes.csv"):
        s = schemes.get((c["vendor"], c["scheme"]))
        if s is None:
            raise SystemExit(f"codes.csv: no scheme {c['vendor']} / {c['scheme']}")
        if c["field"] not in s["rx"].groupindex:
            raise SystemExit(f"codes.csv: scheme {c['scheme']} has no field {c['field']!r}")
        if c["column"] not in COLUMNS:
            raise SystemExit(f"codes.csv: {c['column']!r} isn't a column this tool fills or checks")
        s["codes"].setdefault((c["field"], c["code"]), []).append((c["column"], c["value"]))
    by_vendor = {}
    for (v, _), s in schemes.items():
        for one in v.split("|"):            # vendors sharing a numbering scheme: A|B
            by_vendor.setdefault(one, []).append(s)
    return by_vendor


def decode(schemes, vendor, part):
    """{column: (value, how)} for one part number, or {} when no scheme matches it.
    When several schemes match, the longest match is used; columns two matching codes
    disagree on are left out."""
    best = None
    for s in schemes.get(vendor, []):
        m = s["rx"].match(part)
        if m and (best is None or m.end() > best[1].end()):
            best = (s, m)
    if not best:
        return {}
    s, m = best
    out, clash = {}, set()
    for field, code in m.groupdict().items():
        if code is None:
            continue
        for col, val in s["codes"].get((field, code), []):
            how = f"{s['scheme']}: {field} {code!r}"
            if col in out and out[col][0] != val:
                clash.add(col)
            out.setdefault(col, (val, how))
    for col in clash:
        del out[col]
    return {c: (v, h, s["datasheet_file"], s["page"]) for c, (v, h) in out.items()}


def fields(schemes, vendor, part):
    """(scheme name, {field: code or None}) of the scheme that matches the part number
    (the longest match), or None. A field the pattern allows but the part number
    lacks is None (a base part number without its width code, say)."""
    best = None
    for s in schemes.get(vendor, []):
        m = s["rx"].match(part)
        if m and (best is None or m.end() > best[1].end()):
            best = (s, m)
    return (best[0]["scheme"], best[1].groupdict()) if best else None


def _bytes(density):
    m = re.fullmatch(r"(\d+)\s*([MGT])b", density)
    return int(m.group(1)) << {"M": 20, "G": 30, "T": 40}[m.group(2)] >> 3 if m else None


def _same(a, b):
    try:
        return float(a) == float(b)
    except ValueError:
        return a.strip().lower() == b.strip().lower()


def _package_parts(name):
    """(family, pins, size in mm) of a package name as build.package_name() writes it
    ("TSOP-48 12x20mm", "BGA-63 9x11mm", "16-pin 10.3x10.3mm"); None where not stated.
    Land-grid arrays (LGA, TLGA, ULGA, VLGA, WLGA) are one family: vendors name the
    same package by different thickness classes."""
    m = re.match(r"^([A-Za-z]+)?-?(\d+)?(?:-pin)?(?: stacked)?(?: (\S+))?$", name or "")
    if not m:
        return None, None, None
    fam, pins, size = m.groups()
    if fam and fam.endswith("LGA"):
        fam = "LGA"
    return fam, pins, size if size and size.endswith("mm") else None


def package_agrees(decoded, stored):
    """Whether a decoded package fits one of the packages a stored package cell lists."""
    d = _package_parts(package_name(decoded))
    for have in package_names(stored):
        h = _package_parts(have)
        if all(a is None or b is None or a == b for a, b in zip(d, h)):
            return True
    return False


def conflicts(row, dec):
    """(column, stored, decoded, how) for each decoded value the row disagrees with."""
    out = []
    for col, (val, how, _, _) in dec.items():
        if col == "density":
            have = row.get("total_size_b")
            if have and _bytes(val) and int(have) != _bytes(val):
                out.append(("total_size_b", have, f"{val} = {_bytes(val)}", how))
        elif col == "dies":
            luns, ces = row.get("luns_per_ce"), row.get("ce_count")
            if luns and ces and int(float(luns)) * int(float(ces)) != int(val):
                out.append(("luns_per_ce x ce_count", f"{luns} x {ces}", f"{val} dies", how))
        elif col == "vcc_nominal_v":
            lo, hi = row.get("vcc_min_v"), row.get("vcc_max_v")
            if lo and hi and not float(lo) <= float(val) <= float(hi):
                out.append(("vcc", f"{lo}-{hi}", f"nominal {val} V", how))
        elif col == "package":
            if row.get("package") and not package_agrees(val, row["package"]):
                out.append(("package", row["package"], val, how))
        elif row.get(col) and not _same(row[col], val):
            out.append((col, row[col], val, how))
    return out


def read_parts():
    db = ROOT / "build" / "database.csv"
    files = [db] if db.exists() else sorted((ROOT / "vendors").glob("*/devices.csv"))
    rows = []
    for f in files:
        with open(f, encoding="utf-8", newline="") as fh:
            rows += list(csv.DictReader(fh))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("part", nargs="?", help="a part number to decode")
    ap.add_argument("--vendor", help="the vendor (default: every vendor whose schemes match)")
    ap.add_argument("--check", action="store_true", help="compare the database with the decoded values")
    ap.add_argument("--coverage", action="store_true", help="count the parts a scheme matches, per vendor")
    a = ap.parse_args()
    schemes = load()

    if a.part:
        vendors = [a.vendor] if a.vendor else sorted(schemes)
        found = False
        for v in vendors:
            d = decode(schemes, v, a.part)
            if d:
                found = True
                print(f"{v} {a.part}")
                for col, (val, how, f, page) in sorted(d.items()):
                    print(f"  {col:16s} {val:12s} {how}  [{Path(f).name}, page {page}]")
        if not found:
            print(f"{a.part}: no numbering scheme matches")
            return 1
        return 0

    rows = [r for r in read_parts() if not a.vendor or r["vendor"].lower() == a.vendor.lower()]
    if a.coverage:
        tot, hit = {}, {}
        for r in rows:
            tot[r["vendor"]] = tot.get(r["vendor"], 0) + 1
            if decode(schemes, r["vendor"], r["device_name"]):
                hit[r["vendor"]] = hit.get(r["vendor"], 0) + 1
        for v in sorted(tot):
            print(f"{v:20s} {hit.get(v, 0):4d} of {tot[v]:4d} parts decoded")
        print(f"{sum(hit.values())} of {len(rows)} parts decoded")
        return 0
    if a.check:
        n = decoded = 0
        for r in rows:
            d = decode(schemes, r["vendor"], r["device_name"])
            decoded += bool(d)
            for col, have, want, how in conflicts(r, d):
                n += 1
                print(f"{r['vendor']} {r['device_name']}: {col} is {have}; the part number gives {want} ({how})")
        print(f"{n} conflicts in {decoded} decoded parts")
        return 1 if n else 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
