#!/usr/bin/env python3
"""Check each part's ID bytes against its other columns.

A parallel NAND's ID bytes encode part of its geometry, the same way the Linux kernel
reads them to identify a chip. This tool decodes them and reports where they disagree
with the part's stored columns:

  maker code     the first byte is one of the vendor's JEDEC maker codes
  device code    the classic codes (F1h, DAh, DCh, D3h, ... and their 1.8 V and x16
                 forms) give the voltage class, the bus width and the size of one chip
                 enable (the part's size must be that, or 2, 4 or 8 times it for parts
                 with several dies or chip enables)
  4th byte       page size, spare size, block size and bus width, in the classic
                 layout (bits 1-0 page, bit 2 spare per 512 bytes, bits 5-4 block,
                 bit 6 width). Checked only for parts with 8 or 16 spare bytes per 512:
                 parts with larger spare areas use vendor-specific layouts.

These rules were first checked on the database itself: where they apply, they agreed
with every stored value. A conflict therefore means one of the two values is probably
wrong, and is worth a look at the datasheet. SPI parts are checked only for the maker
code (their device codes aren't standardised), and so are makers with their own device
codes (ISSI's 9Dh).

  python3 utils/check_ids.py              report conflicts (exit status 1 if any)
  python3 utils/check_ids.py --csv out.csv  also write them as CSV
  python3 utils/check_ids.py --vendor Micron
"""
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# JEDEC maker codes of each vendor (several where a vendor's parts carry more than one,
# e.g. Fidelix parts compatible with Hynix's).
MAKERS = {
    "Alliance Memory": {"52"}, "Cypress": {"01"}, "Dosilicon": {"E5", "F8"}, "ESMT": {"C8", "8C", "92"},
    "Eon": {"92", "C8"}, "Etron Technology": {"D5"}, "Fidelix": {"AD", "F8"}, "GigaDevice": {"C8"}, "Hynix": {"AD"},
    "ISSI": {"C8", "9D"}, "Kioxia": {"98"}, "Longsys": {"CD"}, "Macronix": {"C2"}, "Micron": {"2C"},
    "Numonyx": {"20"}, "STMicroelectronics": {"20"}, "Samsung": {"EC"}, "SkyHigh": {"01"},
    "Spansion": {"01"}, "Toshiba": {"98"}, "Winbond": {"EF"}, "XTX": {"0B"},
}

# Maker codes whose device codes follow the maker's own definition, not the classic one:
# ISSI's 9Dh parts define the 2nd ID byte as density, voltage and interface bits (A3h is
# an x16 3.3 V 8 Gb part there, a 1.8 V x8 code in the classic table). Only the maker
# code is checked for them.
OWN_CODES = {"9D"}

# Classic device codes: low nibble -> MiB per chip enable; high nibble -> voltage, width.
_SIZE = {0x2: 64, 0x1: 128, 0xA: 256, 0xC: 512, 0x3: 1024, 0x5: 2048, 0x7: 4096, 0xE: 8192}
_KIND = {0xA: (1.8, "x8"), 0xB: (1.8, "x16"), 0xC: (3.3, "x16"), 0xD: (3.3, "x8"), 0xF: (3.3, "x8")}


def device_code(code):
    """(MiB, volts, width) of a classic device code, or None."""
    hi, lo = code >> 4, code & 0xF
    if hi not in _KIND or lo not in _SIZE or (hi == 0xF and lo not in (0x1, 0x2)) or (hi == 0xD and lo in (0x1, 0x2)):
        return None
    return (_SIZE[lo],) + _KIND[hi]


def num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def check(r):
    """Conflicts of one part: a list of (check, message)."""
    out = []
    ids = [x for x in (r.get("id_bytes") or "").split()]
    if not ids:
        return out
    try:
        b = [int(x, 16) for x in ids]
    except ValueError:
        return [("format", f"ID bytes {r['id_bytes']!r} aren't hex bytes")]
    makers = MAKERS.get(r["vendor"])
    if makers and ids[0].upper() not in makers:
        out.append(("maker code", f"{ids[0]} isn't a maker code of {r['vendor']} ({', '.join(sorted(makers))})"))
    if r.get("interface") != "parallel" or len(b) < 2 or ids[0].upper() in OWN_CODES:
        return out

    width = r.get("bus_width") if r.get("bus_width") in ("x8", "x16") else None
    vmax = r.get("vcc_max_v")
    page, oob, ppb, total = (num(r.get(c)) for c in ("page_size_b", "oob_size_b", "pages_per_block", "total_size_b"))

    d = device_code(b[1])
    if d:
        mib, volts, dwidth = d
        if vmax and (float(vmax) < 2.2) != (volts < 3):
            out.append(("device code", f"{ids[1]} is a {volts:g} V code; Vcc max is {vmax} V"))
        if width and width != dwidth:
            out.append(("device code", f"{ids[1]} is an {dwidth} code; bus width is {width}"))
        if total:
            have = total // 2**20
            if have not in (mib, 2 * mib, 4 * mib, 8 * mib):
                out.append(("device code", f"{ids[1]} is {mib} MiB per chip enable; the part is {have} MiB"))

    if len(b) >= 4 and page and page > 512 and oob and oob * 512 // page in (8, 16):
        e = b[3]
        dpage = 1024 << (e & 3)
        doob = (8 << ((e >> 2) & 1)) * (dpage >> 9)
        dblock = (64 * 1024) << ((e >> 4) & 3)
        dw = "x16" if (e >> 6) & 1 else "x8"
        if dpage != page:
            out.append(("4th byte", f"{ids[3]} gives page {dpage}; page_size_b is {page}"))
        elif doob != oob:
            out.append(("4th byte", f"{ids[3]} gives spare {doob}; oob_size_b is {oob}"))
        if ppb and dblock != page * ppb:
            out.append(("4th byte", f"{ids[3]} gives blocks of {dblock // 1024} KiB; "
                                    f"{ppb} pages of {page} = {page * ppb // 1024} KiB"))
        if width and dw != width:
            out.append(("4th byte", f"{ids[3]} gives {dw}; bus width is {width}"))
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
    ap.add_argument("--vendor")
    ap.add_argument("--csv", type=Path, help="also write the conflicts to this CSV file")
    a = ap.parse_args()
    rows = [r for r in read_parts() if not a.vendor or r["vendor"].lower() == a.vendor.lower()]
    found = [(r, k, m) for r in rows for k, m in check(r)]
    for r, k, m in found:
        print(f"{r['vendor']} {r['device_name']} [{r['id_bytes']}] {k}: {m}")
    checked = sum(1 for r in rows if r.get("id_bytes"))
    print(f"{len(found)} conflicts in {len({id(r) for r, _, _ in found})} of {checked} parts with ID bytes")
    if a.csv:
        with open(a.csv, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["vendor", "device_name", "id_bytes", "check", "conflict"])
            w.writerows([r["vendor"], r["device_name"], r["id_bytes"], k, m] for r, k, m in found)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
