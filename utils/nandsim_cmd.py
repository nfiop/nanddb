#!/usr/bin/env python3
"""Print the command that loads Linux's NAND simulator (nandsim) as a chosen NAND.

nandsim simulates raw (parallel) NAND and takes its identity from the ID bytes it is
given: the kernel decodes the geometry from them (device code and, for newer parts, the
extended 4th byte), exactly as for a real chip. This tool picks a part from the
database, by name or as the closest match to the parameters you give, and prints the
insmod (and modprobe) command with that part's ID bytes.

  python3 utils/nandsim_cmd.py K9F1G08U0D                 by part number
  python3 utils/nandsim_cmd.py --size 1Gb --page 2048     closest part to these
  python3 utils/nandsim_cmd.py --size 4Gb --width x16 --vcc 1.8 --top 5
  python3 utils/nandsim_cmd.py MT29F4G08ABADAWP --delays  also simulate its timings

Matching: every parameter you give is compared with each part that has ID bytes
(sizes on a log scale, so 2 Gb is as far from 1 Gb as from 4 Gb); a part missing a value
you asked for counts as a mismatch. Only parallel parts are considered, since nandsim
has no SPI NAND (use --any-interface to see the others). The parts' values come from the
database (build/database.csv, or vendors/*/devices.csv when it isn't built).

The kernel recognises a chip only if its device code is in its NAND ID table; if
loading fails with "No NAND device found", pick another candidate (--top).
"""
import argparse
import csv
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- data
def read_parts():
    db = ROOT / "build" / "database.csv"
    files = [db] if db.exists() else sorted((ROOT / "vendors").glob("*/devices.csv"))
    rows = []
    for f in files:
        with open(f, encoding="utf-8", newline="") as fh:
            rows += list(csv.DictReader(fh))
    if not rows:
        sys.exit("no database found: run python3 build.py first")
    return rows


def bits(text):
    """'1Gb' / '512Mb' / '2Gbit' / '1GB' -> size in bytes (None if not a size)."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([KMGT])\s*(b|bit|B|byte)?\s*", text or "")
    if not m:
        return None
    n = float(m.group(1)) * {"K": 2**10, "M": 2**20, "G": 2**30, "T": 2**40}[m.group(2)]
    return int(n if m.group(3) in ("B", "byte") else n / 8)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def id_bytes(r):
    b = (r.get("id_bytes") or "").split()
    return [int(x, 16) for x in b if re.fullmatch(r"[0-9A-Fa-f]{2}", x)][:8]


# ---------------------------------------------------------------- matching
def distance(r, want):
    """How far a part is from the wanted parameters (0 = matches all of them)."""
    d = 0.0
    for col, w in (("total_size_b", want.size), ("page_size_b", want.page), ("oob_size_b", want.oob),
                   ("pages_per_block", want.ppb)):
        if w is None:
            continue
        v = num(r.get(col))
        d += 2.0 if not v else abs(math.log2(v / w))
    if want.width and r.get("bus_width") != want.width:
        d += 2.0
    if want.cell and (r.get("cell_type") or "").upper() != want.cell.upper():
        d += 2.0
    if want.vcc is not None:
        hi = num(r.get("vcc_max_v"))
        low = hi is not None and hi < 2.2
        if hi is None or low != (want.vcc < 2.2):
            d += 1.0
    if want.vendor and want.vendor.lower() not in r["vendor"].lower():
        d += 3.0
    return d


def describe(r):
    size = num(r.get("total_size_b"))
    parts = [r["datasheet_capacity"] or (f"{size / 2**27:g}Gb" if size else "?"),
             r.get("bus_width") or "?",
             f"page {r.get('page_size_b') or '?'}+{r.get('oob_size_b') or '?'}",
             f"{r.get('pages_per_block') or '?'} pages/block",
             r.get("cell_type") or "",
             f"{r.get('vcc_min_v')}-{r.get('vcc_max_v')} V" if r.get("vcc_max_v") else ""]
    return ", ".join(p for p in parts if p)


# ---------------------------------------------------------------- command
def module_path():
    if shutil.which("modinfo"):
        try:
            p = subprocess.run(["modinfo", "-n", "nandsim"], capture_output=True, text=True, timeout=10).stdout.strip()
            if p:
                return p
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "/lib/modules/$(uname -r)/kernel/drivers/mtd/nand/raw/nandsim.ko"


def params(r, legacy=False, delays=False):
    ids = id_bytes(r)
    out = []
    if legacy:
        names = ("first_id_byte", "second_id_byte", "third_id_byte", "fourth_id_byte")
        out += [f"{n}=0x{b:02x}" for n, b in zip(names, ids)]
    else:
        out.append("id_bytes=" + ",".join(f"0x{b:02x}" for b in ids))
    if r.get("bus_width") == "x16":
        out.append("bus_width=16")
    if delays:
        for col, name in (("t_r_us", "access_delay"), ("t_prog_us", "programm_delay"), ("t_bers_ms", "erase_delay"),
                          ("t_rc_ns", "output_cycle"), ("t_wc_ns", "input_cycle")):
            v = num(r.get(col))
            if v:
                out.append(f"{name}={math.ceil(v)}")
        out.append("do_delays=1")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("part", nargs="?", help="a part number (or the start of one)")
    ap.add_argument("--vendor")
    ap.add_argument("--size", help="density, e.g. 1Gb, 512Mb, 4Gb")
    ap.add_argument("--page", type=int, help="page size in bytes, e.g. 2048")
    ap.add_argument("--oob", type=int, help="spare bytes per page, e.g. 64")
    ap.add_argument("--ppb", type=int, help="pages per block, e.g. 64")
    ap.add_argument("--width", choices=["x8", "x16"])
    ap.add_argument("--cell", choices=["SLC", "MLC", "TLC", "QLC"])
    ap.add_argument("--vcc", type=float, help="supply voltage, e.g. 3.3 or 1.8")
    ap.add_argument("--any-interface", action="store_true", help="also consider SPI parts (nandsim can't simulate them)")
    ap.add_argument("--top", type=int, default=1, help="show this many candidates (the first one's command is printed)")
    ap.add_argument("--delays", action="store_true", help="also simulate the part's timings (do_delays=1)")
    ap.add_argument("--legacy", action="store_true", help="first_id_byte… parameters, for kernels without id_bytes")
    ap.add_argument("--ko", help="path of nandsim.ko (default: from modinfo)")
    a = ap.parse_args()
    a.size = bits(a.size) if a.size else None
    if a.width is None and a.size is None and not any((a.page, a.oob, a.ppb, a.cell, a.vcc, a.vendor, a.part)):
        ap.error("give a part number or at least one parameter (see --help)")

    rows = [r for r in read_parts() if len(id_bytes(r)) >= 2]
    if not a.any_interface:
        rows = [r for r in rows if r.get("interface") == "parallel"]
    if a.part:
        key = re.sub(r"[^A-Z0-9]", "", a.part.upper())
        rows = [r for r in rows if re.sub(r"[^A-Z0-9]", "", r["device_name"].upper()).startswith(key)]
        if not rows:
            sys.exit(f"no part starting with {a.part} has ID bytes"
                     + ("" if a.any_interface else " (only parallel parts are considered; nandsim has no SPI NAND)"))
    ranked = sorted(rows, key=lambda r: (distance(r, a), len(id_bytes(r)) * -1, r["vendor"], r["device_name"]))
    best = ranked[0]

    if a.top > 1 or not a.part:
        print("# closest parts:" if not a.part else "# matching parts:")
        for r in ranked[:a.top]:
            ids = " ".join(f"{b:02X}" for b in id_bytes(r))
            print(f"#   {r['vendor']} {r['device_name']}: {describe(r)}; ID {ids}; distance {distance(r, a):.2f}")
        print("#")
    print(f"# {best['vendor']} {best['device_name']}: {describe(best)}")
    if best.get("interface") != "parallel":
        print("# note: this is an SPI part; nandsim simulates raw parallel NAND only")
    p = " ".join(params(best, a.legacy, a.delays))
    print("# nandsim needs the mtd and nand modules; insmod doesn't load them itself:")
    print("sudo modprobe -a mtd nand")
    print(f"sudo insmod {a.ko or module_path()} {p}")
    print(f"# or, in one step: sudo modprobe nandsim {p}")
    print("# check with: cat /proc/mtd; unload with: sudo rmmod nandsim")


if __name__ == "__main__":
    main()
