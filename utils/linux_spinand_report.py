#!/usr/bin/env python3
"""Compare the database's SPI NAND parts with Linux's SPI NAND drivers.

Linux identifies an SPI NAND by its ID: the tables of SPINAND_INFO() entries in
drivers/mtd/nand/spi/*.c, one per manufacturer driver. This script reads those tables
from a kernel tree and sorts each SPI part of the database into:

  supported by ID      its ID bytes match an entry (maker code and device bytes)
  supported by name    no ID in the database, but the part number starts with an
                       entry's name ("x" in a kernel name matches any character)
  missing, ID known    its ID matches no entry
  missing, ID unknown  no ID in the database, and no entry by name
  detected as another  its ID matches only another vendor's entry, of another size

and writes the report docs/linux_spi_nand_missing.md (and, with --status, a CSV of
each part's status for the website).

  python3 build.py
  python3 utils/linux_spinand_report.py --linux ~/linux
"""
import argparse
import collections
import csv
import datetime
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Checked in the parts' datasheets: why the kernel's geometry and the database's differ
# (keyed by the start of the kernel entry's name).
NOTE = {
    "TC58C": "The datasheet states the database's page + spare, and its parameter page the same spare: the database is right. The kernel matches this ID to the HRAIG die, with twice the spare.",
    "MX35LF1GE4AB": "The datasheet states (2048+96) and its parameter page 96: the database is right; the kernel entry is for an older die with the same ID.",
    "MX35UF": "The datasheet gives two spare sizes: the database's with on-chip ECC enabled, the kernel's with it disabled (physical). The database has the usable size, the kernel the physical one.",
    "MX35LF2GE4AD": "The datasheet gives two spare sizes: the kernel's with on-chip ECC enabled, the database's with it disabled (physical). The kernel's MX35UF…GE4AD entries use the physical size; these 3 V entries use the usable one.",
    "MX35LF4GE4AD": "The datasheet gives two spare sizes: the kernel's with on-chip ECC enabled, the database's with it disabled (physical). The kernel's MX35UF…GE4AD entries use the physical size; these 3 V entries use the usable one.",
    "W25N01KV": "64 user spare bytes plus 32 of ECC parity: the database (from Winbond's list) has the usable size, the kernel the physical 96 (as the parameter page).",
}
# Checked: why a part is detected as another vendor's device (keyed by part number)
DETECTED_NOTE = {
    "F50L2G41KA(2V)": "ESMT's `C8` table has no entry for device byte `41`, and GigaDevice shares maker code `C8`: "
                      "in the third ID read (dummy byte) `41` matches the GigaDevice entry. An entry in `esmt.c` read "
                      "with an address byte (as ESMT's other entries are) would be found first.",
}


# ---------------------------------------------------------------- the kernel
def kernel_entries(linux):
    out = []
    for f in sorted((Path(linux) / "drivers/mtd/nand/spi").glob("*.c")):
        s = f.read_text(errors="ignore")
        makers = dict(re.findall(r"#define\s+(SPINAND_MFR_\w+)\s+(0x[0-9A-Fa-f]+)", s))
        mf = re.findall(r"\.id\s*=\s*(SPINAND_MFR_\w+)", s)
        mname = re.search(r'\.name\s*=\s*"([^"]+)"', s)
        for m in re.finditer(r'SPINAND_INFO\(\s*"([^"]+)"\s*,\s*(?:/\*.*?\*/\s*)?SPINAND_ID\((\w+)\s*,([^)]*)\)\s*,'
                             r'\s*NAND_MEMORG\(([^)]*)\)', s):
            org = [int(x) for x in re.findall(r"\d+", m.group(4))]
            out.append(dict(file=f.name, vendor=mname.group(1) if mname else "",
                            makers=sorted({int(makers[x], 16) for x in mf if x in makers}), name=m.group(1),
                            ids=[int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]+", m.group(3))],
                            page=org[1], oob=org[2], ppb=org[3], blocks_per_lun=org[4], luns=org[7], targets=org[8]))
    return out


def kernel_version(linux):
    mk = (Path(linux) / "Makefile").read_text()
    h = dict(re.findall(r"^(VERSION|PATCHLEVEL|SUBLEVEL|EXTRAVERSION)\s*=\s*(\S*)", mk, re.M))
    v = f"{h['VERSION']}.{h['PATCHLEVEL']}" + (f".{h['SUBLEVEL']}" if h.get("SUBLEVEL", "0") != "0" else "") \
        + h.get("EXTRAVERSION", "")
    c = subprocess.run(["git", "-C", str(linux), "log", "-1", "--format=%h (%cs)"], capture_output=True, text=True)
    return v, c.stdout.strip()


# ---------------------------------------------------------------- matching
def lin_patterns(name):
    m = re.match(r"(.*?)(\d+)/(\d+)(.*)", name)       # IS37/38SMW01G8B
    names = [m.group(1) + m.group(2) + m.group(4), m.group(1) + m.group(3) + m.group(4)] if m else [name]
    return ["".join("." if c == "x" else c.upper() for c in re.sub(r"[^A-Za-z0-9]", "", n)) for n in names]


def name_match(dbname, e):
    key = re.sub(r"[^A-Z0-9]", "", dbname.upper())
    return any(re.match(p, key) or (len(key) >= 8 and re.match(re.escape(key), p.replace(".", "X")))
               for p in lin_patterns(e["name"]))


def id_match(b, e):
    if not b or b[0] not in e["makers"] or not b[1:]:
        return False
    n = min(len(b) - 1, len(e["ids"]))
    return b[1:1 + n] == e["ids"][:n]


def classify(rows, L):
    res = []
    size = lambda e: e["page"] * e["ppb"] * e["blocks_per_lun"] * e["luns"] * e["targets"]  # noqa: E731
    for r in rows:
        b = [int(x, 16) for x in r["id_bytes"].split()] if r["id_bytes"] not in ("", "n/a") else []
        idm = [e for e in L if id_match(b, e)]
        nm = [e for e in L if name_match(r["device_name"], e)]
        if idm:
            status = "supported"
            same = lambda e: re.sub(r"[^a-z]", "", e["vendor"].lower())[:5] in (  # noqa: E731
                re.sub(r"[^a-z]", "", r["vendor"].lower())[:5], "fores" if r["vendor"] == "Longsys" else "-")
            tot = int(r["total_size_b"]) if r["total_size_b"] else None
            if all(not same(e) and tot and size(e) != tot for e in idm):
                status = "misdetected"
            linux = [e["name"] for e in idm]
        elif nm:
            status = "name-only" if not b else "id-differs"
            linux = [e["name"] for e in nm]
        else:
            status = "missing-id" if b else "missing-noid"
            linux = []
        res.append(dict(r, status=status, linux=sorted(set(linux))))
    return res


# ---------------------------------------------------------------- the report
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--linux", default=str(Path.home() / "linux"))
    ap.add_argument("-o", "--output", default=str(ROOT / "docs" / "linux_spi_nand_missing.md"))
    ap.add_argument("--status", help="also write each part's status to this CSV file")
    a = ap.parse_args()
    L = kernel_entries(a.linux)
    LN = {e["name"]: e for e in L}
    with open(ROOT / "build" / "database.csv", encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["interface"].startswith("SPI")]
    R = classify(rows, L)
    ver, kern = kernel_version(a.linux)
    d = datetime.date.today()
    today = f"{d.day}.{d.month}.{d.year}"
    hx = lambda e: " ".join(f"{x:02X}" for x in [e["makers"][0]] + e["ids"])  # noqa: E731

    def volt(x):
        try:
            return "1.8 V" if float(x["vcc_max_v"]) < 2.2 else "3.3 V"
        except ValueError:
            return "–"

    def parts(names, n=4):
        names = sorted(names)
        return ", ".join(f"`{p}`" for p in names[:n]) + (f" and {len(names) - n} more" if len(names) > n else "")

    st = collections.Counter((x["vendor"], x["status"]) for x in R)
    vendors = sorted({x["vendor"] for x in R})
    o = []
    w = o.append
    w("# SPI NAND parts missing from Linux\n")
    w(f"**These results are true as of {today}.** Linux and the database both change, so parts listed here as "
      "missing may have been added since.\n")
    w(f"A comparison of this database's SPI NAND parts with the SPI NAND drivers of Linux {ver} "
      f"(`drivers/mtd/nand/spi/`, commit {kern}). Generated by `utils/linux_spinand_report.py`. Database: "
      f"{len(R)} SPI parts (quad and octal). Linux lists {len(L)} SPI NAND devices from "
      f"{len({e['vendor'] for e in L})} manufacturers.\n")
    w("Draft Linux entries for the parts missing with a known ID, generated from the database: "
      "[linux_spi_nand_drafts.md](linux_spi_nand_drafts.md).\n")
    w("## How parts were matched\n")
    w("Linux identifies an SPI NAND by its ID: it reads the ID three ways (no dummy byte, an address byte, a dummy "
      "byte), and the first manufacturer table with an entry for that maker code and those device bytes, read that "
      "way, decides the device. So a part counts as **supported** when its ID bytes in the database match a kernel "
      "entry's maker code and device bytes, whatever the kernel calls it.\n")
    w("- **Supported by ID:** the ID bytes match a kernel entry.")
    w("- **Supported by name (probably):** the database has no ID for the part, but its part number starts with a "
      "kernel entry's name (`x` in a kernel name matches any character). The kernel entry's ID is shown; the part "
      "is supported if it returns that ID.")
    w("- **Missing, ID known:** the part's ID matches no kernel entry. The kernel won't detect it.")
    w("- **Missing, ID unknown:** no ID in the database and no kernel entry by that name. Probably missing, but it "
      "can't be confirmed without the ID.")
    w("- **Detected as another device:** the ID matches only another vendor's entry, for a device of another size. "
      "The kernel would find it, with the wrong geometry.\n")
    w("## Summary\n")
    w("| Vendor | SPI parts | Supported by ID | Supported by name | Missing, ID known | Missing, ID unknown | "
      "Detected as another device |")
    w("|---|---:|---:|---:|---:|---:|---:|")
    tot = collections.Counter()
    for v in vendors:
        c = [sum(1 for x in R if x["vendor"] == v), st[(v, "supported")], st[(v, "name-only")],
             st[(v, "missing-id")] + st[(v, "id-differs")], st[(v, "missing-noid")], st[(v, "misdetected")]]
        for i, n in enumerate(c):
            tot[i] += n
        w(f"| {v} | " + " | ".join(str(n) if n else "–" for n in c) + " |")
    w("| **All** | " + " | ".join(f"**{tot[i]}**" for i in range(6)) + " |\n")
    w("Counts are of part numbers. Many are orderable variants of one device (package, temperature grade), so the "
      "lists below group them by ID.\n")

    w("## Missing, ID known\n")
    w("One row per device ID. Each needs a `SPINAND_INFO` entry in the vendor's driver (Longsys parts go in "
      "`foresee.c`, its FORESEE brand). `–` in the Vcc column: the database has no Vcc for the part.\n")
    by = collections.defaultdict(list)
    for x in R:
        if x["status"] in ("missing-id", "id-differs"):
            by[(x["vendor"], x["id_bytes"])].append(x)
    for v in vendors:
        group = [(k, xs) for k, xs in by.items() if k[0] == v]
        if not group:
            continue
        drv = sorted({e["file"] for e in L if e["vendor"].lower().replace(" ", "")[:5] == v.lower().replace(" ", "")[:5]}
                     | ({"foresee.c"} if v == "Longsys" else set()))
        w(f"### {v}" + (f" (driver: `{drv[0]}`)" if drv else " (no Linux driver)") + "\n")
        w("| ID | Parts | Density | Vcc | Page + spare | Note |")
        w("|---|---|---|---|---|---|")
        for (_, idb), xs in sorted(group, key=lambda k: k[0][1]):
            x = xs[0]
            note = ""
            if any(y["status"] == "id-differs" for y in xs):
                note = "kernel has " + "; ".join(sorted({f"`{n}` ({hx(LN[n])})" for y in xs for n in y["linux"]})) \
                    + ", another die"
            pg = f"{x['page_size_b']} + {x['oob_size_b']}" if x["page_size_b"] else "?"
            w(f"| `{idb}` | {parts([y['device_name'] for y in xs])} | {x['datasheet_capacity']} | {volt(x)} | {pg} | {note} |")
        w("")

    w("## Missing, ID unknown\n")
    w("No ID in the database (the datasheet's ID table wasn't read, or isn't there) and no kernel entry by name. "
      "Grouped by family.\n")
    w("| Vendor | Parts | Density | Vcc |")
    w("|---|---|---|---|")
    fam = collections.defaultdict(list)
    for x in R:
        if x["status"] == "missing-noid":
            fam[(x["vendor"], re.split(r"[-(]", x["device_name"])[0], x["datasheet_capacity"], volt(x))].append(x["device_name"])
    for (v, _, cap, vc), ns in sorted(fam.items()):
        w(f"| {v} | {parts(ns)} | {cap} | {vc} |")
    w("")

    w("## Detected as another device\n")
    mis = [x for x in R if x["status"] == "misdetected"]
    if mis:
        w("| Part | ID | Size | Detected as | Why |")
        w("|---|---|---|---|---|")
        for x in mis:
            es = [LN[n] for n in x["linux"]]
            det = "; ".join(f"`{e['name']}` ({e['file']}, {e['page'] * e['ppb'] * e['blocks_per_lun'] * e['luns'] * e['targets'] >> 27} Gb)"
                            for e in es)
            w(f"| `{x['device_name']}` ({x['vendor']}) | `{x['id_bytes']}` | {x['datasheet_capacity']} | {det} | "
              f"{DETECTED_NOTE.get(x['device_name'], '')} |")
    else:
        w("None.")
    w("")

    w("## Geometry the kernel and the database disagree on\n")
    w("Parts the kernel supports, where its entry's geometry differs from the database. Each was checked in the "
      "part's datasheet (the last column).\n")
    note = lambda n: next((v for k, v in NOTE.items() if n.startswith(k)), "")  # noqa: E731
    w("| Kernel entry | Database parts | Database | Kernel | The datasheet |")
    w("|---|---|---|---|---|")
    diff = collections.defaultdict(list)
    for x in R:
        if x["status"] not in ("supported", "name-only"):
            continue
        e = LN[x["linux"][0]]
        mine = dict(spare=x["oob_size_b"], blocks=x["block_count"], page=x["page_size_b"], ppb=x["pages_per_block"])
        lin = dict(spare=e["oob"], blocks=e["blocks_per_lun"] * e["luns"] * e["targets"], page=e["page"], ppb=e["ppb"])
        dd = tuple((k, mine[k], lin[k]) for k in mine if mine[k] and int(float(mine[k])) != lin[k])
        if dd:
            diff[(e["name"], dd)].append(x["device_name"])
    for (n, dd), ns in sorted(diff.items()):
        w(f"| `{n}` ({LN[n]['file']}) | {parts(ns)} | " + ", ".join(f"{k} {a}" for k, a, b in dd) + " | "
          + ", ".join(f"{k} {b}" for k, a, b in dd) + f" | {note(n)} |")
    w("")

    w("## Supported\n")
    w("For reference, the kernel entries that the database's parts matched, and how many part numbers each covers.\n")
    w("| Kernel entry | ID | Parts | Matched by |")
    w("|---|---|---:|---|")
    cov = collections.defaultdict(lambda: [0, set()])
    for x in R:
        if x["status"] in ("supported", "name-only"):
            for n in x["linux"]:
                cov[n][0] += 1
                cov[n][1].add("ID" if x["status"] == "supported" else "name")
    for n, (k, how) in sorted(cov.items()):
        w(f"| `{n}` | `{hx(LN[n])}` | {k} | {', '.join(sorted(how))} |")
    w("")
    unused = [e for e in L if e["name"] not in cov]
    others = sorted({e["vendor"] for e in unused if e["vendor"] not in {x["vendor"] for x in R}})
    w(f"{len(unused)} kernel entries match no part in the database (parts the database doesn't list yet, e.g. from "
      f"manufacturers it doesn't cover: {', '.join(others)}).\n")
    w("## Limits\n")
    w(f"- Only parts with ID bytes can be confirmed either way; the database has none for "
      f"{sum(1 for x in R if x['id_bytes'] in ('', 'n/a'))} of its {len(R)} SPI parts.")
    w("- A device can need more than an ID entry to work well (ECC status, OOB layout, quad modes); this report "
      "only checks that the kernel would identify it.")
    w("- The kernel and the database spell some vendors differently (FORESEE is Longsys' brand).")
    Path(a.output).write_text("\n".join(o), encoding="utf-8")
    if a.status:
        with open(a.status, "w", encoding="utf-8", newline="") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["vendor", "device_name", "status", "linux_entries"])
            wr.writerows([x["vendor"], x["device_name"], x["status"], " ".join(x["linux"])] for x in R)
    print(f"Wrote {a.output}: {len(R)} SPI parts, " + ", ".join(f"{k} {v}" for k, v in
                                                            sorted(collections.Counter(x['status'] for x in R).items())))


if __name__ == "__main__":
    main()
