# NAND Flash Database

A table of NAND flash parts (parallel and SPI) from 22 vendors, one row per part number:
interface, bus width, voltages, geometry (page, spare, block sizes), ID bytes,
timings and more. Every part is backed by a datasheet.

## Get it

Download it from the latest release, in the format you need:

- CSV: <https://github.com/nfiop/nanddb/releases/latest/download/database.csv>
- JSON (an array of objects, one field per column):
  <https://github.com/nfiop/nanddb/releases/latest/download/database.json>
- CBOR (the same array as the JSON):
  <https://github.com/nfiop/nanddb/releases/latest/download/database.cborbin>

An empty cell means the value isn't known; `n/a` means the column doesn't apply to the
part (an SPI clock for a parallel part, for example). In JSON and CBOR, number columns
are numbers, empty cells are `null` and `n/a` cells are the string `"n/a"`. The columns,
units and formats are described in [docs/database_structure.md](docs/database_structure.md). A GitHub
workflow rebuilds all three on every change to the data.

## Build it yourself

Needs only Python 3:

```sh
python3 build.py        # writes build/database.csv, .json and .cborbin
```

`build.py` merges the per-vendor files `vendors/<vendor>/devices.csv`. It stops if the
files disagree on columns, a row is in the wrong vendor's folder, a part is listed
twice, or a number column holds something else. Everything in `build/` is generated.
Don't edit it or commit it.

## Simulate a part with nandsim

`utils/nandsim_cmd.py` prints the `insmod` (and `modprobe`) command that loads Linux's
NAND simulator with a part's ID bytes, so the kernel sees that chip:

```sh
python3 utils/nandsim_cmd.py K9F1G08U0D                  # a part by number
python3 utils/nandsim_cmd.py --size 1Gb --page 2048 --top 5   # the closest parts
python3 utils/nandsim_cmd.py MT29F4G08ABADAWP --delays   # also simulate its timings
```

It matches on density, page, spare, pages per block, width, cell type, voltage and
vendor. Only parallel parts are used, since nandsim has no SPI NAND. `--legacy` writes
the older `first_id_byte=…` form for kernels without `id_bytes`.

`-T` (`--match-with-online-table`) matches with the Linux MTD project's
[NAND flash table](http://www.linux-mtd.infradead.org/nand-data/nanddata.html) instead,
downloaded into a temporary folder on each run. It prefers chips Linux detected fully
(as assessed in 2011). A part that isn't in that table is matched by its parameters and
ID from the database. The site has no valid HTTPS, so the page is fetched over plain
HTTP, together with the Internet Archive's copy; the first to answer is used, within 5
seconds (`--online-timeout`). `--online-table-file` takes a copy saved from a browser.

## Read the CBOR file in C

[`parser/`](parser/) holds a small demo that decodes `database.cborbin` with the QCBOR
library and prints a few columns of each part. It has its own MIT License; build it with
`parser/build.sh`, which also fetches QCBOR (a git submodule).

## How it was made

1. **Parts** come from each vendor's own website (product pages, catalogs), or from a
   named third-party source when the vendor has none.
2. **Datasheets:** each part was matched to a datasheet. Parts with no datasheet to be
   found were removed, and each removal is listed with its reason.
3. **Columns** were filled from each part's datasheet: only values the datasheet
   states, and only by rules that first reproduced the values already known. Where a
   vendor's website and the datasheet disagree, the datasheet wins. Values that weren't
   certain are left for a person to check.
4. **One file per vendor:** the parts are kept in `vendors/<vendor>/devices.csv`,
   merged by `build.py`.

## Governed by a policy

[`docs/data_collection_policy.md`](docs/data_collection_policy.md) is the rulebook. It records
every source, every search, every removed part and why, and every rule used to fill a
column. The main rules:

- **Stated values only:** nothing is guessed from typical values. Part numbers are
  decoded only with the vendor's own numbering chart, written down with its datasheet
  and page in [`part_numbers/`](part_numbers/), and only to fill empty cells.
- **Vendor sources first.**
- **Every value is traceable:** `device_to_datasheet.csv` names each part's datasheet,
  and `filled_from_datasheets.csv` gives, for each value read from a datasheet, the page
  and the place on the page.
- **No quotes from datasheets:** their text is the vendors' copyrighted work, so this
  repository holds only values and locators, not the datasheets or their wording.

## Files

| Path | What |
|---|---|
| `vendors/<vendor>/devices.csv` | The parts, one file per vendor |
| `build.py` | Merges them into `build/database.csv`, `.json` and `.cborbin` |
| `docs/database_structure.md` | The columns, their units and formats, and how CSV, JSON and CBOR store them |
| `docs/data_collection_policy.md` | Sources, rules and decisions |
| `docs/linux_spi_nand_missing.md` | Which SPI NAND parts Linux doesn't support yet (as of 30.11.2026) |
| `device_to_datasheet.csv` | The datasheet of each part |
| `filled_from_datasheets.csv` | Where each value from a datasheet was read: datasheet, page, place on the page |
| `vendors.csv` | Part counts and sources per vendor |
| `ic_packages.csv` | Each IC package (normalized name, e.g. `TSOP-48 12x20mm`) and how many parts come in it; rewritten by `build.py` |
| `utils/review_tui.py` | Terminal tool to review the values the build wasn't sure of; `--core` shows only the core columns (ID, geometry, cell type, width, Vcc) grouped by datasheet, `--core --list` prints them; `--overwrite` browses the parts and changes any value |
| `utils/check_ids.py` | Checks each part's ID bytes against its geometry, width and voltage, as Linux decodes them |
| `utils/check_consistency.py` | Checks each part's columns against each other: density, geometry, size with spare, voltage ranges, read-time pairs, bus width |
| `part_numbers/` | The vendors' part-numbering charts as tables: what each code in a part number means, with the datasheet page of the chart |
| `utils/decode_part.py` | Decodes a part number with those tables; `--check` compares every part's columns with its decoded values |
| `utils/nandsim_cmd.py` | Prints the command that loads Linux's NAND simulator (nandsim) as a part from the database |
| `parser/` | Demo in C: reading `database.cborbin` with QCBOR (MIT License) |

## Use of Claude Code

This repository is an exception in the nfiop project: it is built with the help of
[Claude Code](https://claude.com/claude-code). Building a parts database is not a
particularly interesting task, and done without automation it could take weeks to
months. Claude Code does the repetitive work: reading listings and datasheets,
matching parts to datasheets and filling columns. Every value still follows the
policy above, and anything uncertain is left for a person to check.

## License

This is NOT a fully open-source project per the OSI, as it has a custom license that
does restrict commerical usage somewhat.

Currently, this is the only exception in nfiop project, as all other projects are
licensed under an OSI-approved licenses.

For more details, please see [LICENSE.md](LICENSE.md).

Generally speaking, you're allowed to incorporate this into your own project, either
open source or not, and sell that project of yours with database being integrated.

You're not required to give any changes back, but you must retain proper attribution.

The demo parser in `parser/` is licensed under the MIT License.

### Why this is not using an open-source license for the database?

I worked quite hard on finding datasheets, write a generally comprehensive database
schema and taking care of many manual hard-work tasks around this repository.

Even with Claude Code, the hard part is still manually reviewing changes and ensuring
the database stays consistent and accurate as much as possible.

Therefore, I didn't want someone to take this database and start selling it without
doing any useful innovation around this database.

Regardless of that, I'd like to see this database being adopted in commerical and non
commercial products that do something useful for the world related the NAND flash memories.

