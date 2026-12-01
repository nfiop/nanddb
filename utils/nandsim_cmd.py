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
  python3 utils/nandsim_cmd.py -T --size 1Gb --width x16  match with the online table

Matching: every parameter you give is compared with each part that has ID bytes
(sizes on a log scale, so 2 Gb is as far from 1 Gb as from 4 Gb); a part missing a value
you asked for counts as a mismatch. Only parallel parts are considered, since nandsim
has no SPI NAND (use --any-interface to see the others). The parts' values come from the
database (build/database.csv, or vendors/*/devices.csv when it isn't built).

The kernel recognises a chip only if its device code is in its NAND ID table; if
loading fails with "No NAND device found", pick another candidate (--top).

--match-with-online-table (-T): match with the Linux MTD project's NAND flash table
(%s) instead of the database. It is downloaded into a temporary folder on each run and
deleted afterwards. Its rows give each chip's full ID and whether Linux detected it
correctly (as assessed in 2011); chips Linux detected fully are preferred. If the part
you name isn't in that table, its parameters and ID are taken from the database and the
closest chip in the table is chosen. A few IDs there have an unknown byte (XX); it is
written as 00. The site has no valid HTTPS, so the page comes over plain HTTP; if that
fails, the Internet Archive's copy is used. Both are fetched at once and the first
answer wins, within --online-timeout seconds (default 5). --online-table-file uses a
saved copy.
""" % "http://www.linux-mtd.infradead.org/nand-data/nanddata.html"
import argparse
import csv
import html
import math
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ONLINE_TABLE = "http://www.linux-mtd.infradead.org/nand-data/nanddata.html"
# The site's HTTPS certificate doesn't cover www.linux-mtd.infradead.org, so the page is
# fetched over plain HTTP. Where that fails (a proxy or firewall that blocks or upgrades
# HTTP), the Internet Archive's unmodified copy ("id_") is used, over valid HTTPS.
ONLINE_SOURCES = [ONLINE_TABLE, "https://web.archive.org/web/2024id_/" + ONLINE_TABLE]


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


def fetch(url, timeout, out):
    """Download url into out[url] (bytes, or the exception)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "nandsim_cmd.py"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            out[url] = resp.read()
    except Exception as e:             # reported to the user, never raised
        out[url] = e


def download_table(timeout):
    """The table's page. Every source is fetched at once and the first good answer is
    used, so the wait is at most `timeout` seconds in all. The page is saved into a
    temporary folder (deleted afterwards)."""
    got, threads = {}, []
    for url in ONLINE_SOURCES:
        t = threading.Thread(target=fetch, args=(url, timeout, got), daemon=True)
        t.start()
        threads.append(t)
    deadline = time.monotonic() + timeout
    errors = {}
    while time.monotonic() < deadline and len(errors) < len(ONLINE_SOURCES):
        for url in ONLINE_SOURCES:
            if url in errors or url not in got:
                continue
            data = got[url]
            if isinstance(data, bytes) and b"Full ID" in data:
                with tempfile.TemporaryDirectory(prefix="nanddata-") as tmp:
                    path = Path(tmp) / "nanddata.html"
                    path.write_bytes(data)
                    page = path.read_text(encoding="utf-8", errors="replace")
                if url != ONLINE_TABLE:
                    print(f"# {ONLINE_TABLE} didn't answer first; using the archived copy {url}")
                return page
            errors[url] = getattr(data, "reason", data) if not isinstance(data, bytes) else "no NAND table in the page"
        time.sleep(0.02)
    lines = [f"  {u}: {errors.get(u, f'no answer within {timeout:g} s')}" for u in ONLINE_SOURCES]
    sys.exit("could not download the online table:\n" + "\n".join(lines)
             + "\ntry a longer --online-timeout, or download it in a browser and pass it with"
             " --online-table-file nanddata.html")


def online_parts(local=None, timeout=5.0):
    """The Linux MTD NAND table (downloaded, or a local copy) as rows with the database's
    column names (plus `linux`, how Linux detected the chip)."""
    if local:
        page = Path(local).read_text(encoding="utf-8", errors="replace")
    else:
        page = download_table(timeout)
    cell = lambda c: html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
    table = [[cell(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
             for tr in re.findall(r"<tr.*?</tr>", page, re.S)]
    if not table or "Full ID" not in table[0]:
        sys.exit(f"{ONLINE_TABLE}: no NAND table found in the page")
    rows = []
    for x in (dict(zip(table[0], t)) for t in table[1:]):
        full = re.fullmatch(r"0x([0-9A-Fa-fX]+)", x.get("Full ID", ""))
        mb, page_b = num(x.get("MB")), num(x.get("Page"))
        block = re.fullmatch(r"(\d+)\s*(KB|MB)", x.get("Block", ""))
        if not full or len(full.group(1)) % 2:
            continue
        hexid = full.group(1).upper()
        block_b = int(block.group(1)) * (1024 if block.group(2) == "KB" else 1024 * 1024) if block else None
        if x.get("Full Support") == "TRUE":
            linux = "detected fully"
        elif x.get("All but Size") == "TRUE":
            linux = "detected, but the size is wrong"
        else:
            linux = "not detected correctly"
        rows.append({
            "vendor": x.get("Manufacturer", ""), "device_name": x.get("Part #", ""),
            "interface": "parallel", "bus_width": x.get("Bus", ""),
            "cell_type": {"1": "SLC", "2": "MLC"}.get(x.get("Bits per cell"), ""),
            "page_size_b": f"{page_b:g}" if page_b else "", "oob_size_b": x.get("OOB", ""),
            "pages_per_block": f"{block_b // page_b:g}" if block_b and page_b else "",
            "total_size_b": f"{mb * 2**20:g}" if mb else "",
            "datasheet_capacity": (f"{mb * 8 / 1024:g}Gb" if mb >= 128 else f"{mb * 8:g}Mb") if mb else "",
            "id_bytes": " ".join(hexid[i:i + 2].replace("XX", "00") for i in range(0, len(hexid), 2)),
            "unknown_id_byte": "XX" in [hexid[i:i + 2] for i in range(0, len(hexid), 2)],
            "linux": linux, "full_support": linux == "detected fully",
        })
    return rows


def name_matches(name, key):
    """Part number starts with key (letters and digits only); in the online table a
    lowercase x stands for any character (S30ML128P50xFIx1)."""
    pattern = re.sub(r"[^A-Za-z0-9]", "", name)
    return len(pattern) >= len(key) and all(p == "x" or p.upper() == k for p, k in zip(pattern, key))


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
    if getattr(want, "id_prefix", None) and id_bytes(r)[:2] != want.id_prefix:
        d += 0.5                       # another device code: Linux identifies it differently
    if r.get("full_support") is False:
        d += 0.5                       # Linux didn't detect it fully (online table)
    return d


def describe(r):
    size = num(r.get("total_size_b"))
    parts = [r["datasheet_capacity"] or (f"{size / 2**27:g}Gb" if size else "?"),
             r.get("bus_width") or "?",
             f"page {r.get('page_size_b') or '?'}+{r.get('oob_size_b') or '?'}",
             f"{r.get('pages_per_block') or '?'} pages/block",
             r.get("cell_type") or "",
             f"{r.get('vcc_min_v')}-{r.get('vcc_max_v')} V" if r.get("vcc_max_v") else "",
             f"Linux (2011): {r['linux']}" if r.get("linux") else ""]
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
            val = r.get(col) or ""
            if ";" in val:              # t_r_us "off;on": nandsim has no on-chip ECC, so the ECC-off time
                off, on = val.split(";", 1)
                val = off or on
            v = num(val)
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
    ap.add_argument("-T", "--match-with-online-table", dest="online", action="store_true",
                    help="match with the Linux MTD NAND table (downloaded) instead of the database")
    ap.add_argument("--online-timeout", type=float, default=5.0, metavar="SECONDS",
                    help="with -T: give up downloading after this long (default 5)")
    ap.add_argument("--online-table-file", metavar="HTML",
                    help="with -T: use this saved copy of the table instead of downloading it")
    a = ap.parse_args()
    if a.online_table_file and not a.online:
        ap.error("--online-table-file is for -T")
    a.size = bits(a.size) if a.size else None
    if a.width is None and a.size is None and not any((a.page, a.oob, a.ppb, a.cell, a.vcc, a.vendor, a.part)):
        ap.error("give a part number or at least one parameter (see --help)")

    rows = [r for r in read_parts() if len(id_bytes(r)) >= 2]
    if not a.any_interface:
        rows = [r for r in rows if r.get("interface") == "parallel"]
    key = re.sub(r"[^A-Z0-9]", "", (a.part or "").upper())
    if a.online:
        online = online_parts(a.online_table_file, a.online_timeout)
        named = [r for r in online if name_matches(r["device_name"], key)] if a.part else online
        if a.part and not named:
            # not in the online table: match by the part's parameters from the database
            mine = [r for r in rows if name_matches(r["device_name"], key)]
            if not mine:
                sys.exit(f"{a.part} is in neither the online table nor the database (with ID bytes)")
            src = mine[0]
            print(f"# {a.part} isn't in the online table; closest chips to {src['device_name']}: {describe(src)}; "
                  f"ID {src['id_bytes']}")
            a.size = a.size or num(src.get("total_size_b"))
            a.page = a.page or num(src.get("page_size_b"))
            a.oob = a.oob or num(src.get("oob_size_b"))
            a.ppb = a.ppb or num(src.get("pages_per_block"))
            a.width = a.width or src.get("bus_width") or None
            a.cell = a.cell or src.get("cell_type") or None
            a.id_prefix = id_bytes(src)[:2]
            a.part, named = None, online
        rows = named
    elif a.part:
        rows = [r for r in rows if name_matches(r["device_name"], key)]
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
    print(f"# {best['vendor']} {best['device_name']}: {describe(best)}"
          + ("   (from the online table)" if a.online else ""))
    if best.get("unknown_id_byte"):
        print("# note: the online table gives one ID byte as XX (unknown); it is written as 00")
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
