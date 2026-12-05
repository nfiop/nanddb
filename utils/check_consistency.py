#!/usr/bin/env python3
"""Check that each part's columns agree with each other.

Errors (exit status 1): values that can't all be right.

  density        total_size_b is the density written in datasheet_capacity (1 Gb =
                 2^30 bits)
  geometry       block_count x pages_per_block x page_size_b is total_size_b. For TLC
                 and QLC parts the array may hold more blocks than the stated density
                 (up to 20 % more), never fewer.
  size+spare     total_size_with_oob_b is total_size_b / page_size_b x (page + spare)
  spare          8 to 64 spare bytes per 512 data bytes
  ranges         vcc_min_v < vcc_max_v, vccq_min_v < vccq_max_v
  read time      a t_r_us pair (ECC off;on) has the ECC-off time first and shorter
  bus width      parallel parts are x8, x16 or x8/x16; quad SPI parts x1/x2/x4 or x1;
                 octal SPI parts x8
  counts         planes_per_lun is 1 to 8; luns_per_ce and ce_count are 1 to 16
  ecc            ecc_bits is a whole number from 1 to 72; ecc_step_b is 256 to 4096
                 bytes, a power of two, and given only with ecc_bits; on_chip_ecc is
                 yes or no
  reliability    min_valid_blocks is 90 % to 100 % of block_count; pe_cycles is 1000
                 to 10^7; nop is 1 to 16

Warnings (reported, not an error): values that disagree in the vendors' own
datasheets.

  timing mode    the ONFI timing mode stated (parameter page) allows a shorter read
                 cycle than the datasheet's t_rc_ns (mode 0..5: tRC 100, 50, 35, 30, 25,
                 20 ns). Some datasheets claim a mode their AC table doesn't meet.

  python3 utils/check_consistency.py              errors and warnings
  python3 utils/check_consistency.py --vendor Micron
  python3 utils/check_consistency.py --csv out.csv
"""
import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODE_TRC = {0: 100, 1: 50, 2: 35, 3: 30, 4: 25, 5: 20}
WIDTHS = {"parallel": {"x8", "x16", "x8/x16"}, "SPI": {"x1/x2/x4", "x1"}, "SPI (octal)": {"x8"}}


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def capacity_bytes(s):
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(M|G|T)\s*(b|bit|Bit|B|Byte)?\s*", s or "")
    if not m:
        return None
    bits = float(m.group(1)) * {"M": 2 ** 20, "G": 2 ** 30, "T": 2 ** 40}[m.group(2)]
    return int(bits) if m.group(3) in ("B", "Byte") else int(bits) // 8


def check(r):
    """(level, check, message) for one part."""
    out = []
    err = lambda k, m: out.append(("error", k, m))
    g = {c: num(r.get(c)) for c in ("total_size_b", "page_size_b", "oob_size_b", "pages_per_block",
                                    "block_count", "total_size_with_oob_b", "vcc_min_v", "vcc_max_v",
                                    "vccq_min_v", "vccq_max_v", "planes_per_lun", "luns_per_ce",
                                    "ce_count", "onfi_timing_mode", "t_rc_ns")}
    tot, pg, oob, ppb, blk = (g[c] for c in ("total_size_b", "page_size_b", "oob_size_b",
                                             "pages_per_block", "block_count"))
    cap = capacity_bytes(r.get("datasheet_capacity"))
    if cap and tot and cap != tot:
        err("density", f"{r['datasheet_capacity']} is {cap} bytes; total_size_b is {tot:.0f}")
    if tot and pg and ppb and blk:
        arr = blk * ppb * pg
        if r.get("cell_type") in ("TLC", "QLC"):
            if not tot <= arr <= tot * 1.2:
                err("geometry", f"{blk:.0f} blocks x {ppb:.0f} pages x {pg:.0f} = {arr:.0f}, "
                                f"not within 20 % above total_size_b {tot:.0f}")
        elif arr != tot:
            err("geometry", f"{blk:.0f} blocks x {ppb:.0f} pages x {pg:.0f} = {arr:.0f}; total_size_b is {tot:.0f}")
    if tot and pg and oob and g["total_size_with_oob_b"]:
        want = tot / pg * (pg + oob)
        if want != g["total_size_with_oob_b"]:
            err("size+spare", f"total_size_with_oob_b is {g['total_size_with_oob_b']:.0f}; "
                              f"{tot:.0f} / {pg:.0f} x {pg + oob:.0f} = {want:.0f}")
    if pg and oob and not 8 <= oob * 512 / pg <= 64:
        err("spare", f"{oob:.0f} spare bytes per {pg:.0f}-byte page")
    for lo, hi in (("vcc_min_v", "vcc_max_v"), ("vccq_min_v", "vccq_max_v")):
        if g[lo] is not None and g[hi] is not None and not g[lo] < g[hi]:
            err("ranges", f"{lo} {g[lo]} isn't below {hi} {g[hi]}")
    tr = r.get("t_r_us") or ""
    if ";" in tr:
        off, on = (num(x) for x in tr.split(";"))
        if off is not None and on is not None and not off < on:
            err("read time", f"t_r_us {tr}: the ECC-off time should be the shorter")
    want = WIDTHS.get(r.get("interface"))
    if want and r.get("bus_width") and r["bus_width"] not in want:
        err("bus width", f"{r['bus_width']} for an {r['interface']} part")
    for c, most in (("planes_per_lun", 8), ("luns_per_ce", 16), ("ce_count", 16)):
        if g[c] is not None and not (g[c] == int(g[c]) and 1 <= g[c] <= most):
            err("counts", f"{c} is {r[c]}")
    bits, step = num(r.get("ecc_bits")), num(r.get("ecc_step_b"))
    if bits is not None and not (bits == int(bits) and 1 <= bits <= 72):
        err("ecc", f"ecc_bits is {r['ecc_bits']}")
    if step is not None and (step not in (256, 512, 1024, 2048, 4096) or bits is None):
        err("ecc", f"ecc_step_b is {r['ecc_step_b']}" + ("" if bits is not None else " without ecc_bits"))
    if r.get("on_chip_ecc") not in (None, "", "yes", "no"):
        err("ecc", f"on_chip_ecc is {r['on_chip_ecc']}")
    mvb, pe, nop = num(r.get("min_valid_blocks")), num(r.get("pe_cycles")), num(r.get("nop"))
    if mvb is not None and blk and not blk * 0.9 <= mvb <= blk:
        err("reliability", f"min_valid_blocks {mvb:.0f} of {blk:.0f} blocks")
    if pe is not None and not 1000 <= pe <= 10 ** 7:
        err("reliability", f"pe_cycles is {r['pe_cycles']}")
    if nop is not None and not (nop == int(nop) and 1 <= nop <= 16):
        err("reliability", f"nop is {r['nop']}")
    if g["onfi_timing_mode"] is not None and g["t_rc_ns"]:
        lim = MODE_TRC.get(int(g["onfi_timing_mode"]))
        if lim and g["t_rc_ns"] > lim:
            out.append(("warning", "timing mode", f"ONFI timing mode {r['onfi_timing_mode']} means tRC <= "
                                                  f"{lim} ns; t_rc_ns is {r['t_rc_ns']}"))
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
    ap.add_argument("--csv", type=Path, help="also write the findings to this CSV file")
    a = ap.parse_args()
    rows = [r for r in read_parts() if not a.vendor or r["vendor"].lower() == a.vendor.lower()]
    found = [(r, lvl, k, m) for r in rows for lvl, k, m in check(r)]
    for r, lvl, k, m in sorted(found, key=lambda x: (x[1], x[0]["vendor"], x[0]["device_name"])):
        print(f"{lvl}: {r['vendor']} {r['device_name']}: {k}: {m}")
    errors = sum(1 for f in found if f[1] == "error")
    print(f"{errors} errors, {len(found) - errors} warnings in {len(rows)} parts")
    if a.csv:
        with open(a.csv, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["vendor", "device_name", "level", "check", "finding"])
            w.writerows([r["vendor"], r["device_name"], lvl, k, m] for r, lvl, k, m in found)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
