#!/usr/bin/env python3
"""Compare the database's non-ONFI parallel NAND parts with Linux's NAND ID table.

A parallel NAND chip that has an ONFI (or JEDEC) parameter page describes itself to
Linux. One that hasn't is known to Linux only through the hard-coded table
nand_flash_ids[] in drivers/mtd/nand/raw/nand_ids.c, which Linux searches by ID:

  1. entries listed by their full ID (a few Toshiba, SanDisk and Hynix chips): the
     table gives the whole geometry;
  2. otherwise the device code (the 2nd ID byte):
     - LEGACY_ID_NAND: small-page chips; the table gives the chip size and erase block
       size, and the page is 512 bytes (16 spare bytes);
     - EXTENDED_ID_NAND: the table gives the chip size and bus width only; page,
       spare and block sizes are decoded from the 4th ID byte (nand_decode_ext_id(),
       with the vendor adjustments of nand_toshiba.c and nand_amd.c; Samsung and Hynix
       decode 6-byte MLC IDs their own way, which isn't compared here).

For each parallel part without an ONFI version (onfi_version n/a, or unknown) this
script works out what Linux would find from the part's ID bytes, and compares it with
the part's columns.

  python3 build.py
  python3 utils/linux_raw_nand_report.py --linux ~/linux -o docs/linux_parallel_nand_missing.md
"""
import argparse
import csv
import datetime
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SZ = {"SZ_128": 128, "SZ_256": 256, "SZ_512": 512, "SZ_1K": 1 << 10, "SZ_2K": 2 << 10, "SZ_4K": 4 << 10,
      "SZ_8K": 8 << 10, "SZ_16K": 16 << 10, "SZ_32K": 32 << 10, "SZ_64K": 64 << 10, "SZ_128K": 128 << 10,
      "SZ_256K": 256 << 10, "SZ_512K": 512 << 10, "SZ_1M": 1 << 20, "SZ_2M": 2 << 20, "SZ_4M": 4 << 20}


def size(x):
    x = x.strip()
    return SZ[x] if x in SZ else int(x, 0)


def kernel_table(linux):
    """(full-ID entries, {device code: entry}, vendors with their own ID decoding)."""
    raw = Path(linux) / "drivers/mtd/nand/raw"
    s = re.sub(r"/\*.*?\*/", "", (raw / "nand_ids.c").read_text(errors="ignore"), flags=re.S)
    full, by_code = [], {}
    # {name, {.id}, pagesize, chipsize (MiB), erasesize, options, id_len, oobsize, ...}
    for m in re.finditer(r'\{\s*"([^"]+)",\s*\{\s*\.id\s*=\s*\{([^}]*)\}\s*\},\s*([^,]+),\s*([^,]+),\s*([^,]+),'
                         r'\s*[^,]+,\s*(\d+),\s*(\d+)', s):
        ids = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", m.group(2))][:int(m.group(6))]
        full.append({"name": m.group(1), "id": ids, "page": size(m.group(3)), "chip_mib": size(m.group(4)),
                     "erase": size(m.group(5)), "oob": int(m.group(7)), "x16": "16-bit" in m.group(1),
                     "kind": "full ID"})
    for m in re.finditer(r'LEGACY_ID_NAND\("([^"]+)",\s*(0x[0-9A-Fa-f]+),\s*(\d+),\s*(SZ_\w+),\s*(\w+)\)', s):
        by_code.setdefault(int(m.group(2), 16), {"name": m.group(1), "chip_mib": int(m.group(3)), "page": 512,
                                                 "erase": SZ[m.group(4)], "x16": m.group(5).endswith("16"),
                                                 "kind": "legacy"})
    for m in re.finditer(r'EXTENDED_ID_NAND\("([^"]+)",\s*(0x[0-9A-Fa-f]+),\s*(\d+),\s*(\w+)\)', s):
        by_code.setdefault(int(m.group(2), 16), {"name": m.group(1), "chip_mib": int(m.group(3)), "page": None,
                                                 "erase": None, "x16": m.group(4).endswith("16"), "kind": "extended"})
    return full, by_code


def kernel_version(linux):
    mk = (Path(linux) / "Makefile").read_text()
    h = dict(re.findall(r"^(VERSION|PATCHLEVEL|SUBLEVEL|EXTRAVERSION)\s*=\s*(\S*)", mk, re.M))
    v = f"{h['VERSION']}.{h['PATCHLEVEL']}" + (f".{h['SUBLEVEL']}" if h.get("SUBLEVEL", "0") != "0" else "") \
        + h.get("EXTRAVERSION", "")
    c = subprocess.run(["git", "-C", str(linux), "log", "-1", "--format=%h (%cs)"], capture_output=True, text=True)
    return v, c.stdout.strip()


def num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def linux_view(r, full, by_code):
    """(kind, entry name, {field: Linux's value}) for one part's ID, or None if Linux
    has no entry for it. Fields Linux's decoding can't be followed for are left out."""
    ids = [int(x, 16) for x in r["id_bytes"].split()]
    for e in full:
        if ids[:len(e["id"])] == e["id"]:
            return e["kind"], e["name"], {"page": e["page"], "oob": e["oob"], "erase": e["erase"],
                                          "chip_mib": e["chip_mib"], "x16": e["x16"]}
    e = by_code.get(ids[1]) if len(ids) > 1 else None
    if not e:
        return None
    # a full-ID entry this shorter ID begins: Linux takes it if the remaining bytes match
    maybe = [f["name"] for f in full if len(ids) < len(f["id"]) and f["id"][:len(ids)] == ids]
    if maybe:
        e = dict(e, name=e["name"] + "; or, if the remaining ID bytes match, " + " / ".join(maybe))
    out = {"chip_mib": e["chip_mib"], "x16": e["x16"]}
    if e["kind"] == "legacy":
        out.update(page=512, oob=16, erase=e["erase"])
        return e["kind"], e["name"], out
    if len(ids) < 4:
        return e["kind"], e["name"], out           # the 4th byte isn't in the database
    maker, slc = ids[0], len(ids) < 3 or ((ids[2] >> 2) & 3) == 0
    if maker in (0xEC, 0xAD) and len(ids) >= 6 and not slc:
        return e["kind"], e["name"], out           # Samsung / Hynix 6-byte MLC decoding
    ext = ids[3]
    page = 1024 << (ext & 3)
    oob = (8 << ((ext >> 2) & 1)) * (page >> 9)
    erase = (64 * 1024) << ((ext >> 4) & 3)
    # Toshiba 24 nm SLC (not BENAND): 32 spare bytes per 512, by the 6th ID byte; with
    # fewer bytes in the database, Linux's spare can't be known
    if maker == 0x98 and slc:
        if len(ids) >= 6 and (ids[5] & 7) == 6 and not ids[4] & 0x80:
            oob = 32 * page >> 9
        elif len(ids) < 6:
            oob = None
    out.update(page=page, oob=oob, erase=erase)
    return e["kind"], e["name"], out


def compare(r, view):
    """[(field, database, Linux)] where the two differ."""
    page, oob, ppb, tot, ces = (num(r[c]) for c in ("page_size_b", "oob_size_b", "pages_per_block",
                                                   "total_size_b", "ce_count"))
    ours = {"page": page, "oob": oob, "erase": page * ppb if page and ppb else None,
            "chip_mib": tot // ces >> 20 if tot and ces else None,
            "x16": {"x16": True, "x8": False}.get(r["bus_width"])}
    names = {"page": "page", "oob": "spare", "erase": "block (bytes)", "chip_mib": "MiB per chip enable", "x16": "x16"}
    return [(names[k], ours[k], v) for k, v in view.items() if ours.get(k) is not None and v is not None and ours[k] != v]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--linux", default=str(Path.home() / "linux"))
    ap.add_argument("-o", "--output", default=str(ROOT / "docs" / "linux_parallel_nand_missing.md"))
    ap.add_argument("--status", help="also write each part's status to this CSV file")
    a = ap.parse_args()
    full, by_code = kernel_table(a.linux)
    with open(ROOT / "build" / "database.csv", encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["interface"] == "parallel"]
    # onfi_version n/a: the datasheet never mentions ONFI, or its parameter page claims no
    # ONFI version. Empty: the datasheet mentions ONFI but the version wasn't read.
    onfi = [r for r in rows if r["onfi_version"] not in ("", "n/a")]
    unread = [r for r in rows if r["onfi_version"] == ""]
    parts = [r for r in rows if r["onfi_version"] == "n/a"]
    res = defaultdict(list)
    for r in parts:
        if not r["id_bytes"] or r["id_bytes"] == "n/a":
            res["noid"].append((r, None, None, []))
            continue
        v = linux_view(r, full, by_code)
        if v is None:
            res["missing"].append((r, None, None, []))
            continue
        diff = compare(r, v[2])
        res["differs" if diff else "ok"].append((r, v[0], v[1], diff))

    ver, commit = kernel_version(a.linux)
    d = datetime.date.today()
    today = f"{d.day}.{d.month}.{d.year}"
    o = ["# Parallel NAND parts without ONFI, and Linux's ID table", "",
         f"**These results are true as of {today}.** Linux and the database both change, so parts listed "
         "here as missing may have been added since.", "",
         f"A comparison of this database's parallel NAND parts that have no ONFI parameter page with the NAND "
         f"ID table of Linux {ver} (`drivers/mtd/nand/raw/nand_ids.c`, commit {commit}). Generated by "
         "`utils/linux_raw_nand_report.py`.", "",
         "## How Linux finds a parallel NAND", "",
         "A chip with an ONFI or JEDEC parameter page describes itself, so Linux needs no table entry for it. "
         f"Of the database's {len(rows)} parallel parts, {len(onfi)} state an ONFI version and {len(unread)} more "
         "have a datasheet that mentions ONFI without the version being read; neither are compared here. For a "
         "chip without a parameter page, Linux has only the hard-coded table `nand_flash_ids[]`:", "",
         f"- **By full ID:** {len(full)} entries (some Toshiba, SanDisk and Hynix chips) give the whole geometry.",
         f"- **By device code** (the 2nd ID byte), {len(by_code)} entries:",
         "  - **`LEGACY_ID_NAND`**: small-page chips. The table gives the chip size and the erase block; the page "
         "is 512 bytes with 16 spare.",
         "  - **`EXTENDED_ID_NAND`**: the table gives the chip size and bus width; page, spare and erase block "
         "are decoded from the 4th ID byte (`nand_decode_ext_id()`, with Toshiba's and AMD's adjustments). "
         "Samsung and Hynix decode 6-byte MLC IDs their own way; for those only the size and width are "
         "compared.", "",
         "The parts compared: parallel parts whose `onfi_version` is `n/a` (the datasheet never mentions ONFI, "
         "or its parameter page claims no ONFI version). For each, Linux's view is worked out from "
         "the part's ID bytes and compared with its columns: page, spare, erase block (page x pages per block), "
         "chip size per chip enable, and bus width.", "",
         "- **Detected, as the database describes it:** the ID is in the table, and every value compared agrees.",
         "- **Detected, differently:** the ID is in the table, but Linux would take a different geometry. Such a "
         "part works only if the driver or the device tree overrides it.",
         "- **Missing, ID known:** the device code is in no table entry. Linux can't use the part (it has no "
         "parameter page).",
         "- **ID unknown:** the database has no ID bytes for the part.", "",
         "## Summary", "",
         "| Vendor | Parts | Detected, as described | Detected, differently | Missing, ID known | ID unknown |",
         "|---|---:|---:|---:|---:|---:|"]
    vendors = sorted({r["vendor"] for r in parts})
    tot = Counter()
    for v in vendors:
        c = {k: sum(1 for x in res[k] if x[0]["vendor"] == v) for k in ("ok", "differs", "missing", "noid")}
        n = sum(c.values())
        tot.update(c)
        tot["n"] += n
        o.append(f"| {v} | {n} | " + " | ".join(str(c[k]) if c[k] else "–" for k in ("ok", "differs", "missing", "noid")) + " |")
    o.append(f"| **All** | **{tot['n']}** | **{tot['ok']}** | **{tot['differs']}** | **{tot['missing']}** | **{tot['noid']}** |")
    o.append("")
    o.append("Counts are of part numbers; the lists below group them by ID.")
    o.append("")

    def grouped(items):
        g = defaultdict(list)
        for r, kind, name, diff in items:
            g[(r["vendor"], r["id_bytes"], kind, name, tuple(diff))].append(r)
        return sorted(g.items())

    o += ["## Missing, ID known", "",
          "The device code matches no entry of the table. Without a parameter page, Linux doesn't detect these "
          "parts; an `EXTENDED_ID_NAND` (or full-ID) entry would be needed.", "",
          "| Vendor | ID | Parts | Size | Page + spare | Width |", "|---|---|---|---:|---:|---|"]
    for (vendor, ids, _, _, _), rs in grouped(res["missing"]):
        r = rs[0]
        mib = num(r["total_size_b"]) >> 20 if num(r["total_size_b"]) else None
        o.append(f"| {vendor} | `{ids}` | {', '.join(x['device_name'] for x in rs)} | "
                 f"{f'{mib} MiB' if mib else '?'} | {r['page_size_b'] or '?'} + {r['oob_size_b'] or '?'} | "
                 f"{r['bus_width'] or '?'} |")
    o += ["", "## Detected, differently", "",
          "Linux finds an entry, but would take a different geometry than the database's. The value in brackets "
          "is Linux's.", "", "| Vendor | ID | Parts | Linux entry | Differs |", "|---|---|---|---|---|"]
    for (vendor, ids, kind, name, diff), rs in grouped(res["differs"]):
        d = "; ".join(f"{f}: {a} [{b}]" for f, a, b in diff)
        o.append(f"| {vendor} | `{ids}` | {', '.join(x['device_name'] for x in rs)} | {name} ({kind}) | {d} |")
    o += ["", "## Detected, as the database describes it", "",
          "| Vendor | ID | Parts | Linux entry |", "|---|---|---|---|"]
    for (vendor, ids, kind, name, _), rs in grouped(res["ok"]):
        o.append(f"| {vendor} | `{ids}` | {', '.join(x['device_name'] for x in rs)} | {name} ({kind}) |")
    o += ["", "## ID unknown", "",
          "No ID bytes in the database (the datasheet's ID table wasn't read, or isn't there):", ""]
    byv = defaultdict(list)
    for r, *_ in res["noid"]:
        byv[r["vendor"]].append(r["device_name"])
    for v in sorted(byv):
        o.append(f"- **{v}:** {', '.join(byv[v])}")
    o += ["", "## Notes", "",
          "- Linux's view is worked out here from the ID bytes, as `nand_detect()` would; it wasn't run on hardware.",
          "- The database's ID bytes are as many as the datasheet gives. Where it gives fewer than four, the "
          "page, spare and block Linux would decode aren't known, and only the size and width are compared.",
          "- A part with an ONFI parameter page that the datasheet doesn't mention would also be detected; the "
          "database can't tell.", ""]
    Path(a.output).write_text("\n".join(o), encoding="utf-8")
    if a.status:
        names = {"ok": "detected", "differs": "detected-differently", "missing": "missing-id", "noid": "missing-noid"}
        with open(a.status, "w", encoding="utf-8", newline="") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["vendor", "device_name", "status", "linux_entries"])
            for k, items in res.items():
                for r, _, name, diff in items:
                    wr.writerow([r["vendor"], r["device_name"], names[k], name or ""])
    print(f"Wrote {a.output}: {tot['n']} parts: {tot['ok']} as described, {tot['differs']} differently, "
          f"{tot['missing']} missing, {tot['noid']} without ID")


if __name__ == "__main__":
    main()
