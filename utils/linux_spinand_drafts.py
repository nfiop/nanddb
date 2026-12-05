#!/usr/bin/env python3
"""Draft Linux SPI NAND table entries for the database's SPI parts Linux doesn't know.

Linux identifies an SPI NAND by its ID: each manufacturer driver in
drivers/mtd/nand/spi/ has a table of SPINAND_INFO() entries (name, ID bytes, memory
organization, ECC requirement, operation variants, flags, ECC info). This script reads
those tables from a kernel tree, finds the database's SPI parts whose ID bytes match no
entry, and writes a draft entry for each distinct ID:

  - from the database: the ID bytes, NAND_MEMORG() (bits per cell, page, spare, pages
    per block, blocks per LUN, the maximum bad blocks per LUN from min_valid_blocks,
    planes per LUN, LUNs per target, targets) and NAND_ECCREQ() (ecc_bits, ecc_step_b);
  - not in the database, so marked for checking: the read-ID method (the one the
    driver's entries use), the operation variants, flags and ECC info (copied from the
    most similar entry of the same driver), and the maximum number of bad blocks per
    LUN where the database has no min_valid_blocks (then taken from that entry only
    when it has the same number of blocks; otherwise left as TODO).

The drafts are a starting point for a kernel patch, not a patch: every TODO, and every
value copied from another entry, has to be checked against the part's datasheet.

  python3 build.py
  python3 utils/linux_spinand_drafts.py --linux ~/linux -o docs/linux_spi_nand_drafts.md
"""
import argparse
import csv
import datetime
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- the kernel's tables
def _call(s, start):
    """The text of the parenthesized call that opens at s[start] ('(')."""
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return s[start + 1:i]
    return s[start + 1:]


def _args(text):
    """Top-level comma-separated arguments of a call's text."""
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def kernel_entries(linux):
    """[entry] of every SPINAND_INFO() in the kernel's SPI NAND drivers."""
    spi = Path(linux) / "drivers/mtd/nand/spi"
    out = []
    for f in sorted(spi.glob("*.c")):
        s = re.sub(r"/\*.*?\*/", "", f.read_text(errors="ignore"), flags=re.S)
        defines = dict(re.findall(r"#define\s+(SPINAND_MFR_\w+)\s+(0x[0-9A-Fa-f]+)", s))
        makers = {int(defines[x], 16) for x in re.findall(r"\.id\s*=\s*(SPINAND_MFR_\w+)", s) if x in defines}
        for m in re.finditer(r"SPINAND_INFO\(", s):
            a = _args(_call(s, m.end() - 1))
            if len(a) < 7:
                continue
            idm = re.match(r"SPINAND_ID\(\s*(SPINAND_READID_METHOD_\w+)\s*,(.*)\)$", a[1], re.S)
            org = re.match(r"NAND_MEMORG\((.*)\)$", a[2], re.S)
            ecc = re.match(r"NAND_ECCREQ\(\s*(\d+)\s*,\s*(\d+)\s*\)", a[3])
            if not (idm and org):
                continue
            nums = [int(x) for x in re.findall(r"\d+", org.group(1))]
            out.append({
                "file": f.name, "makers": makers, "name": a[0].strip('"'),
                "method": idm.group(1), "ids": [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]+", idm.group(2))],
                "memorg": nums, "eccreq": (int(ecc.group(1)), int(ecc.group(2))) if ecc else None,
                "variants": re.sub(r"\s+", " ", a[4]), "flags": re.sub(r"\s+", " ", a[5]),
                "rest": [re.sub(r"\s+", " ", x) for x in a[6:]],
            })
    return out


def kernel_version(linux):
    def git(*a):
        return subprocess.run(["git", "-C", str(linux), *a], capture_output=True, text=True).stdout.strip()
    mk = Path(linux) / "Makefile"
    v = ""
    if mk.exists():
        h = dict(re.findall(r"^(VERSION|PATCHLEVEL|SUBLEVEL|EXTRAVERSION)\s*=\s*(\S*)", mk.read_text(), re.M))
        v = f"{h.get('VERSION', '')}.{h.get('PATCHLEVEL', '')}" + (f".{h['SUBLEVEL']}" if h.get("SUBLEVEL", "0") != "0" else "") \
            + h.get("EXTRAVERSION", "")
    return v, git("log", "-1", "--format=%h (%cs)")


# ---------------------------------------------------------------- the database
def read_csv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def common_prefix(names):
    p = names[0]
    for n in names[1:]:
        while not n.startswith(p):
            p = p[:-1]
    return p.rstrip("-_") or names[0]


def draft(group, entries):
    """(driver file or None, C text, notes) for one ID's parts."""
    r = group[0]
    idb = [int(x, 16) for x in r["id_bytes"].split()]
    maker, dev = idb[0], idb[1:]
    drivers = sorted({e["file"] for e in entries if maker in e["makers"]})
    if len(drivers) > 1:
        # a maker code shared by several drivers (C8h: GigaDevice and ESMT): the driver
        # named after the part's vendor
        vendor = re.sub(r"[^a-z]", "", r["vendor"].lower())
        named = [d for d in drivers if d[:-2] in vendor or vendor.startswith(d[:-2])]
        drivers = named or drivers
    mine = [e for e in entries if e["file"] in drivers]
    notes = []
    # read-ID method: the driver's, or a TODO where it uses several
    methods = Counter(e["method"] for e in mine)
    if len(methods) == 1:
        method = next(iter(methods))
    elif methods:
        same_len = Counter(e["method"] for e in mine if len(e["ids"]) == len(dev))
        method = (same_len or methods).most_common(1)[0][0]
        notes.append(f"read-ID method: the driver uses {', '.join(sorted(methods))}; check which this part needs")
    else:
        method = "SPINAND_READID_METHOD_OPCODE_DUMMY"
        notes.append("read-ID method: no driver for this maker code; check the datasheet's READ ID sequence")
    # memory organization
    bpc = {"SLC": 1, "MLC": 2, "TLC": 3, "QLC": 4}.get(r["cell_type"])
    page, oob, ppb, blocks = (num(r[c]) for c in ("page_size_b", "oob_size_b", "pages_per_block", "block_count"))
    planes, luns, ces = num(r["planes_per_lun"]), num(r["luns_per_ce"]), num(r["ce_count"]) or 1
    missing = [c for c, v in (("cell_type", bpc), ("page_size_b", page), ("oob_size_b", oob),
                               ("pages_per_block", ppb), ("block_count", blocks), ("planes_per_lun", planes),
                               ("luns_per_ce", luns)) if v is None]
    bpl = blocks // ((luns or 1) * ces) if blocks else None
    # the most similar entry of the driver: same page, ECC and planes first
    ecc = (num(r["ecc_bits"]), num(r["ecc_step_b"]))

    def score(e):
        o = e["memorg"]
        return ((o[1] == page) * 4 + (e["eccreq"] == ecc) * 3 + (o[6] == planes) * 2 + (o[4] == bpl)
                + (len(e["ids"]) == len(dev)) + (e["ids"][:1] == dev[:1]))
    ref = max(mine, key=score) if mine else None
    mvb = num(r.get("min_valid_blocks"))
    if mvb is not None and blocks and (blocks - mvb) % ((luns or 1) * ces) == 0:
        maxbad = str((blocks - mvb) // ((luns or 1) * ces))     # the datasheet's valid blocks
    elif ref and ref["memorg"][4] == bpl:
        maxbad = f"{ref['memorg'][5]} /* as {ref['name']}: check */"
    else:
        maxbad = "TODO /* max bad blocks per LUN: from the datasheet */"
    v = lambda x, c: str(x) if x is not None else f"TODO /* {c} */"  # noqa: E731
    memorg = (f"NAND_MEMORG({v(bpc, 'bits per cell')}, {v(page, 'page')}, {v(oob, 'spare')}, {v(ppb, 'pages per block')}, "
              f"{v(bpl, 'blocks per LUN')}, {maxbad}, {v(planes, 'planes per LUN')}, {v(luns, 'LUNs per target')}, {ces})")
    if ecc[0] and ecc[1]:
        eccreq = f"NAND_ECCREQ({ecc[0]}, {ecc[1]})"
    elif ecc[0]:
        eccreq = f"NAND_ECCREQ({ecc[0]}, TODO /* step: the datasheet gives none */)"
    else:
        eccreq = "NAND_ECCREQ(TODO, TODO)"
    if ref:
        variants, flags = ref["variants"], ref["flags"]
        rest = ",\n\t\t     ".join(ref["rest"])
        notes.append(f"operation variants, flags and ECC info copied from {ref['name']} ({ref['file']}): check")
    else:
        variants, flags, rest = "TODO /* operation variants */", "0", "TODO /* SPINAND_ECCINFO(...) */"
    if missing:
        notes.append("not in the database: " + ", ".join(missing))
    ids = ", ".join(f"0x{b:02x}" for b in dev)
    name = common_prefix([p["device_name"] for p in group])
    if ref and len(name) > len(ref["name"]):        # Linux names entries by base part number
        name = name[:len(ref["name"])]
    text = (f'\tSPINAND_INFO("{name}",\n'
            f"\t\t     SPINAND_ID({method}, {ids}),\n"
            f"\t\t     {memorg},\n"
            f"\t\t     {eccreq},\n"
            f"\t\t     {variants},\n"
            f"\t\t     {flags},\n"
            f"\t\t     {rest}),")
    return (drivers[0] if len(drivers) == 1 else None), text, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--linux", default=str(Path.home() / "linux"), help="a Linux source tree")
    ap.add_argument("-o", "--output", default=str(ROOT / "docs" / "linux_spi_nand_drafts.md"))
    a = ap.parse_args()
    entries = kernel_entries(a.linux)
    if not entries:
        raise SystemExit(f"no SPINAND_INFO entries under {a.linux}/drivers/mtd/nand/spi")
    parts = [r for r in read_csv(ROOT / "build" / "database.csv")
             if r["interface"].startswith("SPI") and r["id_bytes"] not in ("", "n/a")]
    sheets = {(d["vendor"], d["device_name"]): d["datasheet_file"] for d in read_csv(ROOT / "device_to_datasheet.csv")}

    def known(r):
        b = [int(x, 16) for x in r["id_bytes"].split()]
        return any(b[0] in e["makers"] and b[1:1 + len(e["ids"])] == e["ids"] for e in entries)

    missing = [r for r in parts if not known(r)]
    groups = defaultdict(list)
    for r in missing:
        groups[(r["vendor"], r["id_bytes"].upper())].append(r)
    geo = ("cell_type", "page_size_b", "oob_size_b", "pages_per_block", "block_count", "planes_per_lun",
           "luns_per_ce", "ecc_bits", "ecc_step_b")
    by_driver, skipped = defaultdict(list), []
    for (vendor, ids), g in sorted(groups.items()):
        if len({tuple(p[c] for c in geo) for p in g}) > 1:
            skipped.append((vendor, ids, [p["device_name"] for p in g]))
            continue
        drv, text, notes = draft(g, entries)
        files = sorted({sheets.get((p["vendor"], p["device_name"]), "") for p in g} - {""})
        by_driver[drv or "(no driver for this maker code)"].append((vendor, ids, g, text, notes, files))

    ver, commit = kernel_version(a.linux)
    o = ["# Draft Linux entries for SPI NAND parts Linux doesn't support", "",
         f"**Drafts, true as of {datetime.date.today().day}.{datetime.date.today().month}.{datetime.date.today().year}.** Generated by `utils/linux_spinand_drafts.py` "
         f"from the database and Linux {ver} (`drivers/mtd/nand/spi/`, commit {commit}).", "",
         "Each draft is a `SPINAND_INFO()` entry for one SPI NAND ID the database knows and Linux doesn't "
         "(the parts are those listed under \"Missing, ID known\" in "
         "[the Linux SPI NAND report](linux_spi_nand_missing.md)). They are a starting point for a kernel patch, "
         "not a patch:", "",
         "- **From the database:** the ID bytes after the maker code, `NAND_MEMORG()` and `NAND_ECCREQ()`. "
         "Blocks per LUN are the part's blocks over its LUNs; the spare is the physical one, as Linux counts it; "
         "the maximum bad blocks per LUN are the part's blocks less its minimum valid blocks, per LUN.",
         "- **To check against the datasheet:** the read-ID method (the one the driver's entries use), the "
         "operation variants, flags and ECC info (copied from the most similar entry of the same driver, named "
         "in the comment above each draft), and, where the database has no minimum valid blocks, the maximum "
         "number of bad blocks per LUN (copied only where that entry has the same number of blocks).",
         "- **`TODO`:** a value the database doesn't have yet.",
         "- **The name** is the part numbers' common prefix, cut to the length of the similar entry's name "
         "(Linux names entries by base part number).", ""]
    total = sum(len(v) for v in by_driver.values())
    o.append(f"{total} drafts for {sum(len(x[2]) for v in by_driver.values() for x in v)} part numbers, "
             f"by driver:")
    o.append("")
    o.append("| Driver | Drafts | Part numbers |")
    o.append("|---|---:|---:|")
    for drv in sorted(by_driver):
        o.append(f"| `{drv}` | {len(by_driver[drv])} | {sum(len(x[2]) for x in by_driver[drv])} |")
    o.append("")
    for drv in sorted(by_driver):
        o.append(f"## `{drv}`")
        o.append("")
        o.append("```c")
        for vendor, ids, g, text, notes, files in by_driver[drv]:
            names = [p["device_name"] for p in g]
            o.append(f"\t/* {vendor}, ID {ids}: {', '.join(names[:6])}{' ...' if len(names) > 6 else ''}")
            for fl in files[:2]:
                o.append(f"\t * datasheet: {fl}")
            for n in notes:
                o.append(f"\t * {n}")
            o.append("\t */")
            o.append(text)
            o.append("")
        o.append("```")
        o.append("")
    if skipped:
        o.append("## Not drafted")
        o.append("")
        o.append("Parts that share an ID but differ in their geometry or ECC in the database; one entry can't "
                 "describe them all:")
        o.append("")
        for vendor, ids, names in skipped:
            o.append(f"- {vendor}, ID `{ids}`: {', '.join(names)}")
        o.append("")
    Path(a.output).write_text("\n".join(o), encoding="utf-8")
    print(f"Wrote {a.output}: {total} drafts, {len(skipped)} IDs not drafted")


if __name__ == "__main__":
    main()
