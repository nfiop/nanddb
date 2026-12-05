# Database structure

The database is one table: one row per NAND flash part number, one column per property.
This document describes the columns, the values they can hold, and how the table is
stored in each format. How the values were collected, and from where, is in
[data_collection_policy.md](data_collection_policy.md).

## Files

| File | Format |
|---|---|
| `vendors/<vendor>/devices.csv` | The source: one CSV file per vendor, all with the same header |
| `build/database.csv` | All vendors merged by `build.py`, sorted by vendor and part number |
| `build/database.json` | The same rows as an array of objects, one field per column |
| `build/database.cborbin` | The same array as the JSON file, encoded as CBOR (RFC 8949) |

The three files in `build/` are generated (`python3 build.py`) and published as the
assets of the latest release.

### CSV

UTF-8, comma-separated, with a header row. Fields are quoted only where needed (a comma
or a quote in the value). Two values mean "no value":

- **An empty field: not known.** The part's datasheet and sources don't state it (or
  not in a way that could be tied to the part).
- **`n/a`: doesn't apply to the part.** The column has no meaning for it:

  | Column | `n/a` for |
  |---|---|
  | `t_rc_ns`, `t_wc_ns` | SPI parts (no RE#/WE# read and write cycles) |
  | `onfi_timing_mode` | SPI parts, and parallel parts whose datasheet never mentions ONFI or a parameter page |
  | `onfi_version` | parts whose datasheet never mentions ONFI or a parameter page |
  | `spi_max_clock_mhz` | parallel parts |
  | `vccq_min_v`, `vccq_max_v` | parts whose datasheet never mentions a separate I/O supply (VccQ, VDDQ) |

  These are marked `calculated` in `filled_from_datasheets.csv` (by interface), or name
  the datasheet that never mentions the feature. Any other empty cell stays empty.

### JSON and CBOR

An array of objects (CBOR: an array of maps with text-string keys). Each object has
every column as a key, in the CSV's column order:

- **Empty cells** (not known) are `null`; **`n/a`** cells (doesn't apply) are the string
  `"n/a"`, in number columns too. A program reading a number column should accept a
  number, `null` or `"n/a"`.
- **Number columns** (marked *number* below) are numbers: an integer when the value
  is a whole number, otherwise a floating-point number (in CBOR, a 64-bit float).
- **`t_r_us`** is a number, or an array of two numbers for a pair (see below).
- **Every other column** is a string.

## Columns

### Identity

| Column | Type | Meaning |
|---|---|---|
| `vendor` | string | The manufacturer, as the database names it (`Micron`, `Winbond`, `Alliance Memory`). Matches the folder in `vendors/`. |
| `device_name` | string | The part number, as the vendor's source writes it: an orderable number (`W25N01GVZEIG`) or a base part number (`AS5F12G04SND`), depending on the source. Unique within a vendor. |

### Interface

| Column | Type | Values |
|---|---|---|
| `interface` | string | `parallel`, `SPI` (quad SPI) or `SPI (octal)`. Toggle-mode parts are `parallel`. |
| `bus_width` | string | `x8`, `x16` or `x8/x16` for parallel parts; `x1/x2/x4` for quad SPI (`x1` where the vendor's catalog says so); `x8` for octal SPI. |
| `onfi_version` | string | The ONFI revision the part complies with (`1.0`, `2.2`). A string, since it is a version label, not a quantity. |
| `onfi_timing_mode` | number | The highest ONFI timing mode supported (0 to 5). |
| `spi_max_clock_mhz` | number | The highest SPI clock frequency the datasheet states, in MHz. |
| `id_bytes` | string | The bytes returned by the Read ID command, in hex, separated by spaces, the manufacturer code first (`EF AA 21`). As many bytes as the datasheet gives. |

### Cell and package

| Column | Type | Values |
|---|---|---|
| `cell_type` | string | `SLC`, `MLC`, `TLC` or `QLC`. |
| `package` | string | The package as the source writes it, with dimensions where given (`SON 8x6 mm`, `48-pin TSOP I 12x20mm`). The spelling varies between sources. Where no source names it, the package code in the part number may (as the vendor's numbering chart describes the code). |

### Supply voltages

| Column | Type | Meaning |
|---|---|---|
| `vcc_min_v`, `vcc_max_v` | number | The core supply range, in volts (`2.7` to `3.6`). |
| `vccq_min_v`, `vccq_max_v` | number | The I/O supply range, in volts, for parts with a separate one. |

### Geometry

All sizes are in bytes. Spare bytes (also called OOB) are not part of a page's data size.

| Column | Type | Meaning |
|---|---|---|
| `page_size_b` | number | Data bytes per page (`2048`). |
| `oob_size_b` | number | Spare bytes per page (`64`): the **physical** spare. For a part with on-chip ECC, this includes the bytes the ECC uses for its parity, i.e. the spare seen with the ECC disabled (as the ONFI parameter page and Linux count it), not the smaller part left to the user with the ECC enabled. |
| `pages_per_block` | number | Pages per erase block. |
| `block_count` | number | Erase blocks in the whole part. |
| `planes_per_lun` | number | Planes per LUN (die). |
| `luns_per_ce` | number | LUNs (dies) per chip enable. |
| `ce_count` | number | Chip enables (CE#) of the part. For SPI parts it is 1: the SPI interface has a single chip select (CS#), and a part with several dies selects them by command (marked `calculated`). |
| `total_size_b` | number | The part's data capacity, without spare bytes (`134217728` for 1 Gbit). |
| `total_size_with_oob_b` | number | The capacity including spare bytes. |
| `datasheet_capacity` | string | The density exactly as the source writes it (`1Gb`, `512Mbit`, `64GB`). |

`block_count` and `total_size_with_oob_b` are calculated where the datasheet doesn't state
them but states the rest of the geometry:

- `block_count` = `total_size_b` / (`page_size_b` × `pages_per_block`)
- `total_size_with_oob_b` = `total_size_b` / `page_size_b` × (`page_size_b` + `oob_size_b`)

Such values are marked `calculated` in `filled_from_datasheets.csv`.

### Timings

| Column | Type | Meaning |
|---|---|---|
| `t_rc_ns` | number | Read cycle time, minimum, in ns. |
| `t_wc_ns` | number | Write cycle time, minimum, in ns. |
| `t_r_us` | number, or pair | Page read time (array to register), maximum, in µs. See below. |
| `t_prog_us` | number | Page program time, typical, in µs. |
| `t_bers_ms` | number | Block erase time, typical, in ms. |

#### `t_r_us`: one read time, or two

Parts with on-chip ECC take longer to read a page with the ECC enabled, and their
datasheets state both times. `t_r_us` then holds both, separated by a semicolon: the
time **with on-chip ECC disabled first, then with it enabled**.

| CSV value | Meaning | JSON |
|---|---|---|
| `25` | The datasheet states one read time | `25` |
| `25;60` | 25 µs with on-chip ECC disabled, 60 µs with it enabled | `[25, 60]` |
| `;280` | Only the time with on-chip ECC enabled is stated | `[null, 280]` |
| `25;` | Only the time with on-chip ECC disabled is stated | `[25, null]` |
| (empty) | Not known | `null` |
| `n/a` | Doesn't apply (not used for `t_r_us` today) | `"n/a"` |

A single value is the read time the datasheet gives without telling ECC on from off.
For a part without on-chip ECC, that is simply its read time.

A program reading the JSON or CBOR file should accept a number or a two-element array
here. In C, with QCBOR, the value's type is `QCBOR_TYPE_ARRAY` for a pair; see
[`parser/nanddb_parse.c`](../parser/nanddb_parse.c) for how to step over it.

### ECC

| Column | Type | Meaning |
|---|---|---|
| `on_chip_ecc` | string | `yes` where the datasheet describes an ECC the part runs itself (internal, on-chip or on-die ECC, or an ECC enable bit); `no` for a parallel part whose datasheet states an ECC requirement for the host and never describes an on-chip ECC. |
| `ecc_bits` | number | The ECC strength the datasheet states for the part's data: bits corrected per `ecc_step_b` bytes. The host's minimum requirement, or for a part with on-chip ECC, the strength of that ECC (`8`). |
| `ecc_step_b` | number | The data bytes `ecc_bits` applies to (`512`). A sector stated with its spare bytes ("4bit/528Byte", "per 540 bytes") counts its data bytes only: 528 = 512 + 16. Empty where the datasheet gives a strength without a size ("On chip 8-Bit ECC"). |

### Reliability

| Column | Type | Meaning |
|---|---|---|
| `min_valid_blocks` | number | The fewest good blocks the part is guaranteed to have, over the whole part (the datasheet's N<sub>VB</sub> minimum, or its blocks less the parameter page's bad blocks maximum per LUN times the LUNs). |
| `pe_cycles` | number | Endurance: program/erase cycles per block, as the datasheet states it (usually with the ECC it requires). |
| `nop` | number | Partial programs allowed per page (NOP). |

### Other

| Column | Type | Meaning |
|---|---|---|
| `notes` | string | Free text. An SPI part with several dies says here that they share its one CS# line. |

## Files beside the database

These are kept in the repository, not in the release:

| File | Columns | What |
|---|---|---|
| `device_to_datasheet.csv` | `vendor`, `device_name`, `datasheet_file`, `datasheet_rev`, `how_matched` | The datasheet of each part (the PDFs themselves aren't in the repository). |
| `filled_from_datasheets.csv` | `vendor`, `device_name`, `column`, `value`, `replaced`, `datasheet_file`, `datasheet_rev`, `page`, `rule` | For each value read from a datasheet: the datasheet, the page, and the rule that read it (`replaced` holds the source's value when the datasheet's won). Calculated values have `calculated` as `datasheet_file`. |
| `vendors.csv` | `vendor`, `database_vendor`, `folder`, `found`, `source`, `how_found`, `parts_in_database` | Where each vendor's parts came from. |
| `part_numbers/schemes.csv`, `part_numbers/codes.csv` | see [`part_numbers/README.md`](../part_numbers/README.md) | The vendors' part-numbering charts: what each code in a part number means, with the datasheet and page of the chart. |

A value that is in `vendors/<vendor>/devices.csv` but not in `filled_from_datasheets.csv`
comes from the vendor's own source (product list, catalog or selection guide).

## Website

`utils/build_site.py` builds a static website from the repository into `build/site/`,
and the workflow `.github/workflows/pages.yml` publishes it with GitHub Pages on every
push to `master`. It has:

- **The parts browser** (`site/index.html`, `app.js`, `style.css`): every part in one
  table, with a search (part number, ID bytes, package), filters (vendor, interface,
  cell type, density, bus width, parts with ID bytes) and sorting by any column. A
  compact view shows the main columns, combining a few (Vcc range, page + spare); the
  full view shows all of them. Blank cells are unknown values; `n/a` is greyed out.
  - **A part's page** lists every column with its meaning (from the tables above), its
    value, and where the value came from: the datasheet, page and rule from
    `filled_from_datasheets.csv`, or the vendor's own source. The part's datasheet comes
    from `device_to_datasheet.csv`. The datasheets are named, not linked.
  - **Links:** the filters, sort order and open part are kept in the address, so a view
    or a part can be linked to.
  - **ID lookup:** paste the bytes a READ ID returns, and see every part whose ID matches
    (in full, or as far as the shorter of the two goes), with its status in the Linux
    reports; and the maker code's vendors and, for a parallel chip, what the classic
    device code means.
  - **Downloads:** the whole database (CSV, JSON, CBOR), `ic_packages.csv`, and the
    parts currently shown, as CSV.
- **The documents**, rendered from Markdown: this one, the data collection policy,
  `part_numbers/README.md`, the Linux SPI NAND report and its draft Linux entries, the
  report on parallel NAND without ONFI, and the IC package list as a table. Links between them point to their pages; links to other files point to GitHub.

To build and look at it locally (it needs `pip install markdown-it-py`):

```
python3 build.py
python3 utils/build_site.py
python3 -m http.server -d build/site
```

## Linux reports

Three documents compare the database with Linux, each generated by a script in `utils/`
from a Linux source tree (`--linux`, default `~/linux`):

| Document | Script | What |
|---|---|---|
| `docs/linux_spi_nand_missing.md` | `linux_spinand_report.py` | SPI parts against the SPI NAND drivers' tables |
| `docs/linux_spi_nand_drafts.md` | `linux_spinand_drafts.py` | Draft `SPINAND_INFO()` entries for the SPI parts Linux doesn't know |
| `docs/linux_parallel_nand_missing.md` | `linux_raw_nand_report.py` | Parallel parts without ONFI against Linux's NAND ID table |

The two reports also write each part's status, `docs/linux_spi_status.csv` and
`docs/linux_parallel_status.csv` (`vendor`, `device_name`, `status`, `linux_entries`).
The workflow `.github/workflows/linux-reports.yml` reruns all three against Linux
mainline every week and opens a pull request when they change.

## Checks

`build.py` refuses to build when the vendor files disagree on columns, a row is in the
wrong vendor's folder, a part is listed twice, or a number column holds something that
isn't a number (for `t_r_us`, a number or a pair as above), other than `n/a`. `utils/check_ids.py` checks
each part's ID bytes against its geometry, bus width and voltage, and
`utils/decode_part.py --check` its part number against its density, width, voltage, cell
type and dies. `utils/check_consistency.py` checks the columns against each other:
- the density written in `datasheet_capacity` is `total_size_b`;
- blocks × pages per block × page size is `total_size_b` (TLC and QLC arrays may be up
  to 20 % larger);
- `total_size_with_oob_b` follows from the page and spare sizes;
- 8 to 64 spare bytes per 512;
- each voltage range has its minimum below its maximum;
- an ECC pair in `t_r_us` has the shorter time first;
- the bus width fits the interface;
- planes per LUN are 1 to 8, LUN and CE counts 1 to 16.

An ONFI timing mode that allows a shorter read cycle than `t_rc_ns` is reported as a
warning only, since some datasheets state both. All four checks run on every push
(`.github/workflows/check.yml`).
