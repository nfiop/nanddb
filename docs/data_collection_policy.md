# Data collection policy

How the parts in the database were collected and how each source was turned into rows.
`build_database.py` does the conversion. Rerunning it rebuilds the per-vendor part lists,
`vendors/<vendor>/devices.csv`, from the vendor folders and datasheets (the previous files
are copied to `backups/` first). `build.py` merges them into one `build/database.csv`.
Where this document says `database.csv`, it means that merged file, i.e. all the
vendor files together.

## Principles

0. **Files.**
   - **The parts:** one file per vendor, `vendors/<vendor>/devices.csv`. The folder is
     named exactly as the `vendor` column (`Etron Technology`, `Longsys` …); it sits next
     to that vendor's source folder when their names differ.
   - **Datasheets:** which datasheet a part came from (`datasheet_file`, `datasheet_rev`)
     is kept apart, in `device_to_datasheet.csv`, keyed by vendor and device name.
   - **Who writes them:** both are written by `build_database.py`, which needs the local
     sources (vendor folders, `datasheets/`) that aren't in the repository.
   - **The merged files:** `build.py` needs only the repository. It merges the vendor
     files into `build/database.csv`, `build/database.json` and `build/database.cborbin`.
     - **JSON:** an array of objects, one field per column.
     - **CBOR:** the same array, encoded as CBOR (RFC 8949).
     - **Types:** in both, number columns are numbers, empty cells are `null`, and the
       other columns are strings (`onfi_version` stays a label such as "1.0").
     - **Checks:** `build.py` stops if the files' headers differ, a row is outside its
       own vendor's folder, a part appears twice, or a number column holds a non-number.
     - **Generated, not edited:** all three are generated files, never committed
       (`build/` is in `.gitignore`). The GitHub workflow
       `.github/workflows/build-database.yml` builds them on every push and publishes
       them as release assets.
     - **Verified:** at the first run, the JSON matched the CSV cell for cell, and the
       CBOR decoded back to exactly the JSON.
   - **Former single file:** the parts used to be one `database.csv`, until the user had
     it split by vendor. The split was checked: merging the vendor files gives back the
     same header, rows and order.
1. **Vendor sources first.** Part lists come from each vendor's own website: product
   pages, selector tools, or exported catalogs. A third-party source is used only when the
   vendor no longer exists or has no listing, and it is named below. For ST, Numonyx
   and Cypress, the source is a datasheet found through a web search; for Toshiba and
   Kioxia, datasheets and listings found through Google and alldatasheet.com; for
   Samsung and Fidelix, files found through a Google search (see below). One of the Samsung files is
   a third party's NAND support list that also covers other makers; it is the main
   source for Hynix (plus four Hynix datasheets), and adds parts to Micron, ST and Toshiba (see **NAND Flash Support
   List**).
2. **One row per part number**, exactly as the vendor lists it. Some vendors list
   orderable part numbers (with package, temperature and packing codes; Micron, Winbond,
   Spansion). Others list only the base part number for several packages (GigaDevice,
   ISSI). Rows are not expanded or merged across these two styles.
   - **One exception: different IDs** (user's decision, 5.12.2026). A base part number
     whose datasheet lists its orderable numbers with different device IDs (Macronix
     `MX35UF4G24AD`: `-Z4I` `B5h`, `-Z4I8` `F5h`) becomes one row per orderable, each
     with its own ID, since one row can't hold both. Orderables with the same ID stay
     one row.
3. **Only stated values are filled in.** If a source doesn't give a value, the column
   stays empty, to be filled later from the datasheet (begun: see **Filling empty columns
   from datasheets**).
   - **`n/a`, not empty, where a column doesn't apply** (user's decision, 5.12.2026):
     SPI cycle times and ONFI timing modes of SPI parts, the SPI clock of parallel parts,
     ONFI fields where the datasheet never mentions ONFI, VccQ where it never mentions a
     separate I/O supply. An empty cell now always means "not known". See the entry
     **Columns that don't apply: `n/a`** below.
   - **The datasheet wins** (user's rule). Where a vendor source (website, catalog,
     support list) and the part's datasheet state different values, the datasheet's
     value is used. The replaced value is kept in `filled_from_datasheets.csv`
     (`replaced` column).
   - **Exception, `package`:** it is never replaced, because sources and product lists
     name the same package differently (`WSON 8x6mm` / `8-WSON (8x6mm)`). It is only
     filled when empty.
   - **Nothing is assumed from typical values.**
   - **Part numbers** are decoded only with the vendor's own numbering chart, as printed
     in its datasheets. The charts are written down, with their datasheet and page, in
     `part_numbers/` (user's decision, 4.12.2026; before, nothing was taken from part
     numbering). A decoded value only fills an **empty** cell, after every datasheet
     rule. Where both are known, they must agree (`utils/decode_part.py --check`, run on
     every push).
4. **Calculated values are only exact ones:**
   - `total_size_b`: the stated density converted to bytes (1 Gb = 2^30 bits =
     134,217,728 bytes).
   - `total_size_with_oob_b`: density plus spare area, calculated only when the page
     and spare sizes are both given (`total / page × (page + spare)`).
   - `block_count`: when the datasheet doesn't state the number of blocks but states
     density, page size and pages per block (`total / (page × pages per block)`).
     Decided by the user on 30.11.2026; before, these went to the stage-2 review list.
   - `ce_count` of SPI parts: 1, since the SPI interface has a single chip select (CS#).
     A part with several dies (`luns_per_ce` above 1) selects the die by command, and
     its `notes` say that the dies share the one CS# line. Decided by the user on
     4.12.2026.
   Calculated values have `calculated` as their datasheet in `filled_from_datasheets.csv`.
5. **Not recorded (for now):** part status (production, EOL, NRND), temperature range,
   ECC requirement, automotive grade, read modes and similar properties.
6. **Nominal voltages are not converted into ranges.** `vcc_min_v`/`vcc_max_v` are
   filled only when the source gives a range (Winbond, Spansion). A nominal value such
   as "3.3V" isn't recorded, because the actual range differs between vendors.
7. **No duplicates within a vendor.** Part numbers are compared with punctuation and
   spaces ignored. A part found twice for the same vendor is kept once, from the first
   source read. The same part number can appear under two vendors when each vendor's
   own source lists it. This happens for the S34ML…G1 line, which moved from Spansion to
   Cypress to SkyHigh: `S34ML02G1`, `S34ML04G1` and `S34ML08G1` are under both Cypress
   (from its datasheets) and SkyHigh (from its website).
8. **No quotes from datasheets in published files (copyright).** Datasheet text,
   wording and layout are the vendors' copyrighted work, so the published files don't
   quote it. They hold only facts (values) and locators.
   - **What is published:** the values in `vendors/*/devices.csv`; the datasheet of each
     part in `device_to_datasheet.csv`; and, for every value filled from a datasheet,
     `filled_from_datasheets.csv`. That file gives the datasheet, its revision where
     known, the page, and the place on the page in our own words, e.g. "ONFI parameter
     page, bytes 80-83 (page size)" or "timing table: page program time (typical)".
   - **What stays local:** the words each value was read from. They are kept, for
     checking, in `TODO/local/filled_quotes.csv`, and the review list
     (`TODO/stage2/check_values.csv`, `stated_as`) also stays local. `TODO/` isn't
     committed.
   - **Not redistributed:** the datasheet PDFs themselves (`datasheets/`), and the text
     extracted from them (`text_cache/`).
   - **This document:** it uses short phrases from datasheets only to name the wording a
     rule recognises.
9. **Parts left out when no datasheet can be found.** A few listed parts were removed
   because no datasheet could be found for them. They're kept in one list, `DROPPED`
   in `build_database.py`, each with its reason. Every rebuild prints them, and deleting
   an entry brings the part back. Currently:
   - **Toshiba (38):** 18 parts from the 2016 catalog, 7 from the 2016 brochure and 7
     from the 2012 product list, all with no datasheet found. Also 6 from the
     third-party NAND Flash Support List: `TH58NVG3D4BTG00`, `TC58NVG1D4BTG00` and
     `TC58NVG0S3BFT00` (no datasheet), and `TH58NVG4D4C`, `TC58NVG2D4B` and `TC58NVG3D4C` (the parts
     themselves couldn't be found anywhere else; probably misspelt or shortened
     numbers).
   - **Micron (50):** `MT29F2T08EELCHD4-R:C`, `MT29F2T08EELCHD4-T:C`,
     `MT29F8T08GULDHD5-R:D`, `MT29F8T08GULDHD5-T:D`, `MT29F8T08GLLBHL4-36QA:B`,
     `MT29F4T08EULEEM4-T:E`, `MT29F128G08CBCEBL05B3WC1-M`, `MT29F1T08GBLCEJ4:C`,
     `MT29F2T08GELDHD4-M:D`, `-R:D` and `-T:D`, `MT29F16G08ABECBM72A3WC1L`,
     `MT29F16T08EWLCHD6-R:C` and `-T:C`, `MT29F2T08EMLEEJ4-R:E` and `-T:E`,
     `MT29F32G08CBCCBL73A3WC1L`, `MT29F2G01ABBGDM79A3WC1L`,
     `MT29F4T08EMLCHD4-R:C` and `-T:C`, `MT29F8T08GULCEM4:C`,
     `MT29F8T08EULCHD5-R:C` and `-T:C`, `MT29F1T08GBLDHN58R3WC1-M` and `-R`,
     `MT29F256G08EBHBFB16C3WC1-F` and `-R`, `MT29F4T08GMLDHD4-R:D` and `-T:D`,
     `MT29F16T08GWLCEM5:C`, `MT29F16T08GWLDHD8-R:D`, `MT29F8T08EWLEEM5-T:E`,
     `MT29F512G08EBLKEB47T3WC1-F`, `MT29F512G08EBLEEJ4-T:E`,
     `MT29F512G08EBLEEB47R3WC1-R`, `MT29F512G08EBHBFJ4-R:B`, `MT29F512G08EBHAFJ4-3ITF:A`,
     `MT29F4T08GMLCEJ4:C`, `MT29F4T08GELBHL4-36QA:B`, `MT29F1G01ABBFDWB-IT:F`,
     `MT29F1T08GBLCEN48R3WC1-R`, `MT29F1T08EBLCHD4-R:C` and `-T:C`, and
     `MT29F1T08EELEEJ4-R:E` and `-T:E`, `MT29F256G08EBCCGB16E3WC1-M`,
     `MT29F2G01ABAGDM79A3WC1L`, `MT29F2T08GELCEJ4:C`,
     `MT29F4G01ABBFDWB-IT:F` and `MT29F32G08ABEABM73A3WC1L`.
   - **Longsys (5):** `F35SQA001G-VWT`, `F35UQA001G-VWR`, `F35UQB004G-WWT`,
     `F35UQA002G-WWR` and `F35UQB004G-W2R`.
   - **ESMT (4):** `F50D2G41KB(2P)`, `F50L2G41KB(2P)`, `F59L1G81KA(2U)` and
     `F59L8G81KSA(2R)`.
   - **Etron Technology (2):** `EM73C044VCD-H` and `EM73D044VCG-H`.
   - **Dosilicon (36):** `DS35M12C-IB`, `DS35M4GM-IB`, `DS35M4GM-JB`, `DS35M4GE-IB`,
     `DSND6G08S3Q-ID`, `DS35Q2GD-IB`, `FMND1G08S3D-IE`, and 29 more marked "X" in `TODO/stage1/last_datasheets_found.txt` (listed in
     the Dosilicon section).
   - **Hynix (5):** `HY27UU088G5M`, `HY27UU08AG5M`, `HY27UH084G2M`, `HY27UT084G2M` and
     `HY27UW08BGFM`, all from the support list.
   - **Winbond (12):** all W25N02MW, W25N04MW and W25N08MW parts.
   - **XTX (1):** `PN27G02ABGG`.
   - **Bulk review of `TODO/stage1/check_unsure.csv` (176):** Winbond 106, Micron 31, Numonyx 23,
     Toshiba 14 and Macronix 2. Their candidate datasheet doesn't cover them (see "Bulk
     review" in the Datasheets section). They were removed for now at the user's request
     and may be added back if a datasheet turns up; each is in `DROPPED` with its
     candidate datasheet named in the reason.
   - **Set aside (21):** Winbond 16 (all W35N01JW parts) and Micron 5
     (MT29F1G08ABAEA…`:E`). Whether their candidate datasheet covers them can't be
     decided; the rows are kept in `TODO/stage1/check_unsure_later.csv`.

   Each part is named in its vendor's section below.

## IC package list (`ic_packages.csv`)

`build.py` writes `ic_packages.csv` on every build: one row per IC package, with the
number of parts that come in it (added 5.12.2026 at the user's request). The `package`
column holds the sources' own text, with 147 spellings, so each cell is split into its
packages (at commas and slashes) and each is named in one form, `family-pins size`.
- **Family:**
  - all BGA variants (FBGA, VFBGA, TFBGA, TBGA, LBGA, VBGA) are `BGA`;
  - TSOP I, TSOP1 and TSP are `TSOP`;
  - SOP and SOIC are `SOIC`;
  - Winbond's "SON" is `WSON`;
  - ULGA, TLGA, VLGA and WLGA stay apart.
- **Pins and body size:** only as stated. The size is written smaller side first.
  - **Not a size:** a ball matrix ("5x5 ball array") or an exposed pad ("3.4X4.3EP").
  - **Toshiba's codes are decoded** (`P-TFBGA63-0911` is `BGA-63 9x11mm`).
  - **The one exception:** WSON packages of these parts are all 8-pad.
- **Partly stated entries** stay as they are: `TSOP-48` without a size, `48-pin 12x20mm`
  without a family. So one physical package can appear in several rows (`BGA-63`,
  `BGA 9x11mm`, `BGA-63 9x11mm`). Merging them is an open task (`TODO/open_tasks.md`):
  either complete names with standard sizes, marked as inferred, or look each package
  up in the part's datasheet.

A part counts once for each package it comes in. CI checks that the committed list is
up to date.

## Website (5.12.2026)

The user asked for a website for the database on GitHub Pages
(`utils/build_site.py`, `.github/workflows/pages.yml`; what it shows is in
`database_structure.md`, "Website").

- **What it publishes:** only what the repository already holds: the database files,
  `ic_packages.csv`, the documents, and the two locator files (`device_to_datasheet.csv`,
  `filled_from_datasheets.csv`) packed into `provenance.json` for the parts' pages. Like
  those files, it names datasheets and pages and never quotes them.
- **Unknown vs. not applicable:** blank cells are unknown values; `n/a` is shown greyed
  out (the user's choice).
- **Datasheet links:** not yet decided by the user. The datasheets aren't in the
  repository, so the site names each part's datasheet without linking it.
- **Built from the repository alone:** the site needs only `build.py`'s output and the
  committed files, so the workflow can rebuild it on every push.

## Column conventions

| Column | Convention |
|---|---|
| `interface` | `parallel`, `SPI`, or `SPI (octal)`. Toshiba's Toggle-interface parts are recorded as `parallel` (their VccQ range is filled in). |
| `bus_width` | `x8` or `x16` for parallel; `x1/x2/x4` for quad SPI; `x8` for octal SPI. Micron's catalog gives `x1` for its SPI parts. |
| `datasheet_capacity` | the density exactly as the source writes it (`1Gb`, `512Mb`, `64GB`) |
| `package` | the source's package text, with dimensions where given |
| `id_bytes` | hex bytes separated by spaces, manufacturer code first (`20 73`) |
| `datasheet_file`, `datasheet_rev`, `how_matched` | not in `database.csv`: kept in `device_to_datasheet.csv`, one row per part with a known datasheet (see **Datasheets** below). `datasheet_rev` is filled only for datasheets from a vendor folder. |

## Sources, per vendor

| Vendor | Folder / file | Where it came from | Parts |
|---|---|---|---|
| Alliance Memory | `vendors/Alliance Memory/serial.txt`, `eol-serial.txt`, `slc-parallel` | alliancememory.com: SPI NAND tables, current and end-of-life (copied as text), and the AS9F parallel SLC page (saved as HTML; the `slc-parallel.txt` next to it is empty) | 27 |
| Cypress | `Cypress/S34ML01_02_04G1_RevV_3-20-18.pdf`, `Cypress/S34ML08G1.pdf` | **Two datasheets found by a generic Google search for Cypress NAND flash devices. Both are hosted by DigiKey.** | 4 |
| Dosilicon | `Dosilicon/*.html`, `datasheets/` | dosilicon.com (Dongxin Semiconductor) `PPI NAND Flash` and `SPI NAND Flash` product lists, saved as HTML; plus datasheets found through a Google search for "Dosilicon DSND8G08S3N", hosted on onewaytech.com | 82 (73 from the product lists, 9 from datasheets; 36 removed) |
| Eon | `Eon/devices.txt` | **alldatasheet.com** (Eon is gone and has no listing of its own) | 3 |
| ESMT | `ESMT/*.html` | esmt.com.tw `Parallel NAND` and `Serial NAND` product lists, saved as HTML, one file per page of the list (5 + 4 pages) | 36 (34 from the lists, 4 removed; +4 from datasheets) |
| Etron Technology | `Etron/*.html` | etron.com `SPI NAND Flash` page, saved as HTML | 24 (2 removed) |
| GigaDevice | `GigaDevice/*.xlsx` | gigadevice.com product selector, exported as Excel (parallel NAND; SPI NAND WLCSP) | 26 |
| ISSI | `ISSI/copied-from-website.txt` | issi.com NAND tables (SPI, automotive SPI, parallel, automotive parallel), copied as text | 52 |
| Longsys | `Lexar/*.html` | **longsys.com** storage products page, saved as HTML. Longsys owns the FORESEE and Lexar brands; the listed parts are FORESEE SPI NAND. | 24 (9 from longsys.com, 5 removed; 15 from FORESEE datasheets) |
| Macronix | `MXIC/*.html` | mxic.com.tw `SLC NAND Flash` and `Serial NAND Flash` product pages, saved as HTML (15 pages) | 41 (43; 2 removed in the check_unsure review) |
| Micron | `Micron/*-nand_full-catalog.csv` | micron.com part catalog, exported as CSV (SLC, MLC, TLC, QLC) | 104 (+54 from datasheets found through Google and DuckDuckGo searches: Mouser/DigiKey copies, alldatasheet.com listings and an octopart.com copy; +5 from the NAND Flash Support List; 50 removed; 31 more removed in the check_unsure review, 5 set aside; now 127) |
| Numonyx | `Numonyx/NAND01G-B2B, NAND02G-B2C.pdf`, `Numonyx/parts_from_datasheet.txt`, `Numonyx/NAND02GW3B2DN6E.PDF` | **Both PDFs were found through a Google search.** The NAND01G-B2B/NAND02G-B2C datasheet is hosted by DigiKey; the part list in the text file was copied from its device summary. `NAND02GW3B2DN6E.PDF` is a Numonyx NAND product line card (2009) that came up in a Google search. | 51 (49 from Numonyx documents; +2 from a Numonyx datasheet on alldatasheet.com: `NAND08GW3C2A`, moved from ST, and `NAND16GW3C4A`; 23 removed in the check_unsure review; now 28) |
| SkyHigh | `SkyHigh/*.html` | skyhighmemory.com series pages, saved as HTML: ONFI SLC NAND ML-1, ML-2, ML-3, MS-1, MS-2, SL, and the SPI NAND overview | 25 |
| STMicroelectronics | `ST/NAND128 256 512 01G.pdf`, `ST/from_NAND_datasheet.txt` | **A datasheet found through a Google search, which led to a DigiKey-provided copy of the datasheet.** The part list in the text file was copied from the datasheet's product list. | 16 (+1 from an uploaded datasheet, `NAND04GA3C2A`; +7 from the NAND Flash Support List; `NAND08GW3C2A` moved to Numonyx) |
| Spansion | `Spansion/Spansion-from-Mouser` | **Mouser catalog page** (PDF). Spansion is defunct, so there is no vendor website to look into. Only the `SPANSION SLC NAND FLASH` table is used; the NOR tables are skipped. | 19 |
| Winbond | `Winbond/*Online Purchasing Guide.csv` | winbond.com online purchasing guides, exported as CSV (QSPI, octal, parallel ONFI) | 300 (422; 106 removed in the check_unsure review, 16 set aside) |
| XTX | `XTX/SPI NAND.xlsx`, `XTX/parallel NAND.xlsx` | XTX product lists (SPI NAND, parallel NAND), as Excel files | 48 |
| Toshiba, Kioxia | `Toshiba Kioxia/*.PDF` | **Found by searching Google for the TC58NV series, and on alldatasheet.com.** Every file is an alldatasheet.com copy. Some files are not datasheets but product listings (a catalog, a brochure, a product list). | 87 + 4 (+1 Toshiba from the NAND Flash Support List; +1 Toshiba from a datasheet found through a Google search; 38 Toshiba parts removed, see below; 14 more removed in the check_unsure review; now 79 in all) |
| Samsung | `Samsung/*.pdf`, `Samsung/sources.txt` | **A Google search for "Samsung NAND pdf"**, which led to two Samsung datasheets and a third-party NAND support list, hosted on the sites listed in `sources.txt` | 145 (7 from datasheets in `Samsung/`, 28 from datasheets on alldatasheet.com and 80 from multi-device datasheets, both found through a Google search, 30 from the support list) |
| Hynix | `Samsung/ourdev_600104JXGI2K.pdf`, `datasheets/HY27*.PDF` | **The third-party NAND Flash Support List** (see below), plus four Hynix datasheets found while searching for parts of that list | 22 (15 from the support list, 7 from datasheets; 5 removed) |
| Fidelix | `Fidelix/FMND2GxxU3J_5F00_Rev00.pdf`, `Fidelix/models.txt`, `Fidelix/sources.txt` | **A Google search for "Kingston SLC NAND pdf"**, which led to a Fidelix datasheet hosted on e2e.ti.com (URL in `sources.txt`) | 10 (6 from `Fidelix/`, 4 from a Fidelix datasheet in `datasheets/`) |
| | | **Total** | **1297** |

### What each source gives

- **Alliance Memory:**
  - SPI list: density, bus width, max SPI clock, package, and full geometry (page,
    spare, pages per block, block count). The script checks that the geometry adds up
    to the density. The end-of-life list gives only density and part number.
  - Parallel (AS9F) page: the product table gives density, bus width, package and speed
    (→ `t_rc_ns`). Its `Remarks` column gives page and spare size (`2K page, 128B
    Spare`). The page's second table, a part-numbering guide, isn't used.
  - **SPI datasheet of July 2020** (`datasheets/alliancememory-spi-nand-flash-july2020-rev1-0.pdf`,
    Rev 1.0, uploaded later).
    - **Where it came from:** the user found it through a Google search for
      `AS5F32G04SND-08LIN`. The link on alliancememory.com was broken, so the copy was
      downloaded from scribd.
    - **What it covers:** seven orderable numbers on its cover: `AS5F31G04SND-08LIN`,
      `AS5F32G04SND-08LIN`, `AS5F34G04SND-08LIN`, `AS5F38G04SND-08LIN`,
      `AS5F12G04SND-10LIN`, `AS5F14G04SND-10LIN` and `AS5F18G04SND-10LIN`.
    - **Linked to:** the two that are in the database as orderable numbers,
      `AS5F32G04SND-08LIN` and `AS5F34G04SND-08LIN`. It gave them page 2048 + 128 bytes,
      64 pages per block, block count and package.
    - **Not added:** the other five, which are in the database by base part number (from
      the vendor's SPI list), as principle 2 requires.
    - **Base parts kept on the newer datasheet:** the matcher would have moved four base
      parts (`AS5F12G04SND`, `AS5F14G04SND`, `AS5F31G04SND`, `AS5F38G04SND`) to this 2020
      document, because it names their orderables on its cover. Hand confirmations in
      `TODO/stage1/check_unsure.csv` keep them on the January 2026 family datasheet (Ver
      3.2), the newer document for the same devices.
- **Cypress:**
  - Sources: two Cypress datasheets, found by a generic Google search for Cypress NAND
    flash devices. Both copies are hosted by DigiKey. No listing from a Cypress website
    was used.
    - the S34ML01G1/02G1/04G1 datasheet (1, 2 and 4 Gb, 3 V SLC), document 002-00676
      Rev \*V, revised March 20, 2018.
    - the S34ML08G1 datasheet (8 Gb, x8, 3 V), document 002-00483 Rev \*H, revised
      January 12, 2016. S34ML08G1 is a dual-die stack
      of two S34ML04G1 dies.
  - **One row per device, by base part number** (`S34ML04G1`), as the datasheets name
    them. The datasheets don't list orderable part numbers one by one, only an ordering
    code scheme with a table of valid combinations, and those aren't expanded into rows.
  - **Same part numbers as SkyHigh:** `S34ML02G1`, `S34ML04G1` and `S34ML08G1` are also
    in the database under SkyHigh. These are the same products under a later owner. Both
    rows are kept, each with its own source's data (see principle 7).
  - **S34ML01G1, 02G1, 04G1** (from the 1/2/4 Gb datasheet):
    - `bus_width` `x8/x16`: the datasheet covers both. A x16 page of 1024+32 words is
      recorded in bytes (2048+64), the same as x8.
    - Page 2048+64 bytes and 64 pages per block (features list); `block_count` = maximum
      valid blocks (Table 17); `planes_per_lun` 1 / 2 / 2 (Table 1).
    - Vcc 2.7–3.6 V (Table 18); ONFI 1.0 (features list).
    - `t_r_us` 25 (max), `t_rc_ns` 25 and `t_wc_ns` 25 (min), from Table 20.
    - `t_prog_us` 200 and `t_bers_ms` 2 (01G1) or 3.5 (02G1/04G1), typical, from Table 23.
  - **S34ML08G1** (from its own datasheet):
    - x8 only. Per die, the same geometry as S34ML04G1. `block_count` 8192 (Table 8.1,
      both dies); `planes_per_lun` 2.
    - Vcc, ONFI 1.0, `t_r_us`, `t_rc_ns`, `t_prog_us` and `t_bers_ms` from the
      datasheet's features list. It gives no write cycle time; for full details it
      refers to the S34ML04G1 datasheet, and that isn't copied over.
  - **ID bytes are left empty** for all four:
    - For S34ML01G1/02G1/04G1, the x8 and x16 versions have different IDs (Table 14),
      and one row covers both.
    - For S34ML08G1, the ID depends on the chip-enable configuration. With two CE# each
      die reads `01 DC 90 95 54`; with one CE# the device reads `01 D3 D1 95 58`, which
      the datasheet's errata calls an error that Cypress doesn't plan to fix.
  - Packages: 48-pin TSOP 12x20x1.2mm and 63-ball BGA 9x11x1mm (both datasheets).
  - Cell type: SLC, from the datasheet title.
- **Dosilicon:**
  - Both pages have a product list table: type, part number, density, voltage (nominal),
    speed, temperature, package. The first row under the header is the site's filter
    row (`Screening`), not a part, and is skipped.
  - **eMMC is excluded:** the parallel page also lists 5 eMMC parts (DS55B…, 64GB/128GB).
    These are managed NAND, not raw NAND.
  - The saved part numbers have the site's copy-button text stuck to them (`Click on the Copy Parameter` or `点击复制参数`). It is removed. Spaces around the dash are
    removed too (`DS35M1GA - IB` → `DS35M1GA-IB`).
  - One part is written on the site with the letter O instead of a zero:
    `DSND8GO8S3N-JD`. It is recorded as `DSND8G08S3N-JD`, matching its `-ID` sibling.
  - Speed: an `ns` value (parallel) goes into `t_rc_ns`, an `MHz` value (SPI) into
    `spi_max_clock_mhz`.
  - **Parts added from datasheets** (8 parts).
    - **How the datasheets were found:** a Google search for "Dosilicon DSND8G08S3N"
      led to onewaytech.com, a website hosting these Dosilicon datasheets. They were
      saved in `datasheets/` under the site's numeric file names.
    - **Found in other devices' datasheets:** the 8 devices weren't looked up
      themselves. They were found in the product lists of datasheets for other devices
      of the same family.

    | Datasheet (file) | Looked up for | Devices found and added |
    |---|---|---|
    | FMND4GXXX3C, 3V/1.8V x8/x16 4G-bit NAND, Rev.03, Jan 17, 2020 (`1681798392704230.pdf`; another copy is `1668483861879328.pdf`, whose text extracts scrambled) | FMND4G08S3C / FMND4G08U3C (in the product lists) | `FMND4G08L3C`, `FMND4G16S3C`, `FMND4G16L3C`, `FMND4G16U3C` |
    | DSND8GXXX3N, 3V/1.8V x8/x16 8G-bit NAND, Rev.05, Jun 03, 2021 (`1682234541613188.pdf`, and a copy `1682559008281285.pdf`) | DSND8G08S3N (the part searched for) and DSND8G08U3N | `DSND8G08L3N`, `DSND8G16S3N`, `DSND8G16L3N`, `DSND8G16U3N` |

    - **Values:**
      - Each row is a product-list entry: base part number, organization (→
        `bus_width`), Vcc range (S = 1.7–1.95 V, L = 2.5–3.0 V, U = 2.7–3.6 V, as
        listed) and package. The package is given as `VFBGA, TSOP` for every row, and
        is recorded that way.
      - Density comes from the title, and `cell_type` SLC from the part-numbering
        legend (classification digit 3 = SLC, large block).
      - The product list has no orderable suffix (-IA, -ID …), so these rows are base
        numbers.
      - A device is skipped when a part from the dosilicon.com lists already starts
        with its number (e.g. FMND4G08S3C, covered by `FMND4G08S3C-IA`).
    - **The other datasheets add no devices; they only provide datasheets for parts
      already listed:**
      - FMND1GXXX3D and FMND2GXXX3D (parallel);
      - DS35X1GA, DS35X1GB, DS35X2GA and DS35X2GB (SPI). Several of these were
        uploaded more than once, and `1700018753332526.pdf` is a copy of the existing
        `C725999.pdf`.
    - **Read by** `dosilicon_from_datasheets()` in `build_database.py`.
  - **Orderable parts matched through the family datasheets' wildcards** (32 parts).
    The onewaytech.com datasheets are written for a whole family, named with wildcards
    (`DS35X2GAXXX`, `DSND8GXXX3N`, `FMND1GXXX3D`). They don't list the orderable
    numbers, which carry temperature and package suffixes (-IB, -A2E, -JD …), so the
    automatic matching can't link them. Each part was instead decoded with the
    datasheet's own part-numbering system, and confirmed by hand in
    `TODO/stage1/check_unsure.csv`. In each case the package code agrees with the package in
    the dosilicon.com list.

    | Datasheet | Parts confirmed |
    |---|---|
    | DS35X2GAXXX, Rev.09 (Sep 15, 2022) (`1695698453800537.pdf`) | `DS35M2GA-IB/-JB/-A2B/-A2E`, `DS35Q2GA-IB/-JB/-A2B/-A2E` (temperature I / J / A2; package B = WSON 6x8, E = BGA 24 5x5) |
    | DS35X1GBXXX, Rev.05 (Aug. 05. 2022) (`1695374450309336.pdf`) | `DS35M1GB-IB/-ID`, `DS35Q1GB-IB/-ID` (package B = WSON 6x8, D = WSON 6x5) |
    | DSND8GXXX3N, Rev.05 (Jun 03, 2021) (`1682234541613188.pdf`) | `DSND8G08S3N-ID/-JD`, `DSND8G08U3N-IA/-ID` (package A = TSOP1 48, D = 63 FBGA 9x11) |
    | FMND1GXXX3D, Rev.06 (Oct 23, 2020) (`1692081930715871.pdf`) | `FMND1G08U3D-JA` (temperature J, package A = TSOP1 48) |
    | DS35X2GBSXXX, Rev.02 (Feb. 14, 2025) (`DS35X2GBSXXX_rev02.pdf`, uploaded later) | `DS35M2GBS-` and `DS35Q2GBS-` `A1B/A1E/A2B/A2E/IB` (10 parts; temperature I / A1 = Automotive Grade 1 −40~125 °C / A2 = Grade 2; package B = WSON 6x8, E = BGA24 5x5). Its product list names only DS35M2GBS and DS35Q2GBS. |
    | DSND8GXXX3Q, Rev.03 (Jul.09.2026) (`DSND8GXXX3Q_rev03.pdf`, uploaded later) | `DSND8G08S3Q-IA/-ID/-JD`, `DSND8G08U3Q-IA/-ID` (temperature I / J, package A = TSOP1 48, D = 63 FBGA 9x11). The datasheet's product list names only DSND8G08S3Q and DSND8G08U3Q, so it adds no devices. |
    | DSND4GXXX3D, Rev.05 (Jun.30.2026) (`DSND4GXXX3D_rev05.pdf`, uploaded later) | `DSND4G08S3D-A2D/-IA/-ID`, `DSND4G08U3D-A2D/-IA/-ID` (temperature I / A2, package A = TSOP1 48, D = 63 FBGA 9x11). Its product list names only DSND4G08S3D (1.65–1.95 V) and DSND4G08U3D, so it adds no devices. The user's list (`TODO/stage1/last_datasheets_found.txt`) marked the three S3D parts "X" (no datasheet), but this datasheet covers them, so they were linked rather than removed. |
    | DSND8GXXX3M, Rev.07 (Sep 16, 2026) (`DSND8GXXX3M_rev07.pdf`, uploaded later) | `DSND8G08S3M-ID/-JD` (temperature I / J, package D = 63 FBGA 9x11). Its product list also names **DSND8G08U3M** (x8, 2.7–3.6 V, VFBGA, TSOP), which is not on dosilicon.com; it was added as a base part number, like the DSND8GXXX3N devices. |

    - **Rejected** ("no" in `TODO/stage1/check_unsure.csv`; they stayed on the find-online list, now the find-later list):
      - `DS35Q2GA-A1B`: "A1" isn't a temperature code in the DS35X2GA numbering (C, E, I,
        J, A2).
      - `FMND1G08S3D-IE`: package "E" isn't in the FMND1GXXX3D numbering (A, B, C, D, F).
      - `DS35M2GBS-…` / `DS35Q2GBS-…` were first rejected against the DS35X2GB
        datasheets, which have no "S" version. They were matched later to the
        DS35X2GBS datasheet (see the table).
    - **Later uploads with nothing new:** `FMND1G08S3D.pdf` is a byte-identical copy of
      `Fidelix FMND1G08S3D.pdf` (FMND1GXXX3D Rev.09, Sep. 8. 2016). Its numbering has no
      package E either, so `FMND1G08S3D-IE` stays unmatched even though the user's list
      paired it with this file. It was then removed (no datasheet found). `FMND2G08U3D-IA.pdf` and `FMND2G08S3D-ID.pdf` are
      byte-identical copies of `Fidelix FMND2G08S3D-ID.pdf` (FMND2GXXX3D Rev.06, Jul 10,
      2020, Dosilicon-branded). Among identical copies the file name closest to the part
      is used, so the FMND2G08U3D parts now point to `FMND2G08U3D-IA.pdf`.
      `DS35Q2GA.pdf` is DS35X2GA Rev.06 (Jun 11,
      2021), older than the Rev.09 used above. `DS35Q1GB.pdf` and `DS35M1GB.pdf` are two
      identical copies of DS35X1GB Rev.05.
    - **Suffix meaning, checked against the numbering:** a suffix such as `-IA` or `-JD`
      gives both the temperature range and the package. So `DSND8G08S3Q-IA` (I =
      −40 to 85 °C, A = TSOP1 48) and `DSND8G08S3Q-JD` (J = −40 to 105 °C, D = 63 FBGA
      9x11) differ in package and temperature range, while capacity and voltage are the
      same. ChatGPT had said they differed only in package.
    - **Still without a datasheet:** no datasheet in `datasheets/` covers the other
      families: DS35X12C, DS35X1GD, DS35X2GD, DS35X4GB/GD/GE/GM, DS35X8GM, DSND6G… and
      DSND8G…3I. All their parts were later removed (see below). `DS35Q2GD-IB` went last:
      the user's list first named a file `C541907.pdf` for it, which was never uploaded,
      and the user then confirmed it has no datasheet.
  - **Removed** (no datasheet found), from the dosilicon.com SPI and parallel NAND lists:
    - `DS35M12C-IB` (DS35X12C family, 1.8 V, 512 Mb, WSON 8x6);
    - `DS35M4GM-IB` and `DS35M4GM-JB` (DS35M4GM, 1.8 V, 4 Gb, WSON 8x6), both orderable
      parts of DS35M4GM. The 3.3 V `DS35Q4GM-IB` is kept.
    - `DS35M4GE-IB` (DS35M4GE, 1.8 V, 4 Gb, WSON 8x6). The 3.3 V `DS35Q4GE-IB` is kept.
    - `DSND6G08S3Q-ID` (DSND6G08S3Q, parallel, 1.8 V, 16 Gb, VFBGA 63 9x11mm), the only
      orderable part of DSND6G08S3Q. `DSND6G08U3Q-ID` and `DSND6G08S3S-ID` are kept.
    - **Restored:** `DS35Q2GBS-A1B`, `-A1E`, `-A2B`, `-A2E` and `-IB` were removed for
      having no datasheet: the DS35X2GB datasheets have no "S" version. They were put
      back when the DS35X2GBS datasheet was uploaded (see below).

    No datasheet for these families was found.
  - **Removed, second batch** (29 parts marked "X" — no datasheet found — in the user's
    `TODO/stage1/last_datasheets_found.txt`):
    - SPI, 1.8 V: `DS35M12C-ID`, `DS35M1GD-IB`, `DS35M2GD-IB`, `DS35M4GB-A1B/-A1E/-A2B/-A2E/-IB/-JB`,
      `DS35M4GD-IB`, `DS35M8GM-A2G/-IG`;
    - SPI, 3.3 V: `DS35Q12C-IB/-ID`, `DS35Q1GD-IB`, `DS35Q2GA-A1B`,
      `DS35Q4GB-A1B/-A1E/-A2B/-A2E/-IB`, `DS35Q4GD-IB`, `DS35Q4GE-IB`, `DS35Q4GM-IB`,
      `DS35Q8GM-A2G/-IG`;
    - parallel: `DSND6G08S3S-ID`, `DSND6G08U3Q-ID`, `DSND8G08S3I-ID`.
    - Then `DS35Q2GD-IB` (DS35Q2GD, SPI, 3.3 V, 2 Gb), removed separately.
    - Then `FMND1G08S3D-IE` (parallel, 1.8 V, 1 Gb, VFBGA 48 6.5x5). Neither FMND1GXXX3D
      datasheet (Rev.06 2020, Rev.09 2016) names it or has a package E or a 48-ball
      6.5x5 package. All remaining Dosilicon parts have a datasheet.
- **ESMT:**
  - The pages use `<div>` rows instead of an HTML table. Each row holds the part name
    and the values grade, density, bus width, voltage (nominal), speed, temperature,
    package, remarks (ECC), and status.
  - The list is paginated (10 rows per page). Each saved file is one page, and all
    files are read.
  - ESMT lists the same part name once per temperature grade (commercial, industrial,
    automotive). Since temperature isn't recorded, these rows are merged into one per
    part. Packages are combined from all rows. A value the rows disagree on is left
    empty, which happens only for the SPI clock of `F50D1G41LB(2M)` and `F50D2G41XA(2B)`.
  - Part names are kept as ESMT writes them, including the code in parentheses
    (`F59L1G81LB(2M)`). `F50L2G41XA(2B)` and `F50L2G41XA(2BE)` are different parts
    (WSON and LGA).
  - An entry like `F59D1G81MB&F59D1G161MB(2M)` names two parts, x8 and x16, sharing
    the code. It is split into `F59D1G81MB(2M)` and `F59D1G161MB(2M)`.
  - Speed: parallel `25ns` → `t_rc_ns`; serial clock → `spi_max_clock_mhz`. Where a
    clock is given as two values (`83/104MHz`), the higher one is used.
  - **More datasheets** (8 files uploaded to `datasheets/`): F50D2G41XA, F50D4G41XB,
    F50L1G41LB, F50L2G41XA, F59D2G81KA, F59D4G81KA, F59D4G81XB and F59D8G81XA (2Y).
    - **Matching:** each names its device with ESMT's code in parentheses, e.g. `F50D4G41XB (2X)`. They were matched automatically to `F50D4G41XB(2X)`, `F50L1G41LB(2M)`,
      `F50L2G41XA(2B)`, `F59D2G81KA(2N)`, `F59D4G81KA(2R)`, `F59D4G81XB(2X)` and
      `F59D8G81XA(2Y)`. `F50D2G41XA.pdf` is a byte-identical copy of the F50D2G41XA
      datasheet already used.
    - **The "E" versions:** at first they weren't covered. Each datasheet's ordering
      information lists only the orderable parts of its own code, and none lists an "…E"
      version or defines "E". They were later matched to their own datasheets (see the
      third batch below).
    - **Removed** (no datasheet found): `F50D2G41KB(2P)` (2Gb, 8-contact WSON). None of
      the ESMT files mentions it.
  - **A second batch of datasheets** (13 files). Some were found by a Google search for
    other models.
    - **Linked:** 7 parts already in the database got their own datasheets, matched
      automatically: `F59D2G81XA(2B)`, `F59L1G81MB(2M)`, `F59L2G81KA(2N)`,
      `F59L2G81XA(2B)`, `F59L4G161KA(2R)`, `F59L4G81KSA(2N)` and `F59L4G81XB(2X)`.
      - `F59L4G81XB` was uploaded twice in two different editions (`.PDF` and `.pdf`).
      - `F59D4G81KA.PDF` is another edition of a datasheet already used.
    - **Added** (4 devices in no ESMT list, each from its own datasheet):
      - `F59L1G81LA(2Y)`: 1Gb, 48 pin TSOPI / 63 ball BGA / 67 ball BGA;
      - `F59L4G81CA(2L)`: 4Gb, 4096 + 256-byte page;
      - `F59L2G81A`: 2Gb;
      - `F59L1G81A`: 1Gb, Vcc 2.6–3.6 V as stated.

      `F59L2G81A` and `F59L1G81A` are named without a code in parentheses, as their
      datasheets print them.
    - **Values:** the same columns as the list rows, read from each datasheet: x8
      parallel, the packages in its ordering information (in ESMT's wording), the Vcc
      range, page + spare, density, and `t_rc_ns` from the speed grade (25 ns). Read by
      `esmt_from_datasheets()` in `build_database.py`.
  - **A third batch of datasheets** (7 files), found by Google and DuckDuckGo searches for
    the ESMT parts still without a datasheet. Six parts were matched automatically, each
    to its own datasheet:
    - `F50D2G41XA(2BE)`, `F50D4G41XB(2XE)` and `F50L2G41XA(2BE)`: each "E" version has its
      own datasheet, titled with the "E" code, e.g. `F50D2G41XA (2BE)`.
      - Each lists one orderable part, in an 8-contact LGA 8x6mm package:
        `F50D2G41XA-83RAG2BE`, `F50D4G41XB-83RAIG2XE` and `F50L2G41XA-104RAG2BE`.
      - None of them says what "E" stands for. On the esmt.com.tw list, the (2BE) parts
        differ from their (2B) parts only in package (LGA instead of WSON). The (2X) and
        (2XE) versions of F50D4G41XB are both listed as LGA, so "E" isn't just a package
        letter. It is kept as part of the name, as ESMT writes it.
      - The "no" rows these parts had against the (2B)/(2X) datasheets were removed.
    - `F50L2G41KA(2V)`, `F59L4G81KA(2R)` and `F59L8G81XA(2Y)`. `F59L4G81KA` was uploaded in
      two editions (`F59L4G81KA.pdf` and `ESMT-F59L4G81KA(2R).pdf`).
    - **No new models** in this batch.
    - **Every remaining ESMT part has a datasheet.**
    - **Removed** (no datasheet found): `F50L2G41KB(2P)` (3.3V 2Gb, 8-contact WSON), like
      its 1.8V sibling `F50D2G41KB(2P)`.
    - **Removed** (no datasheet found): `F59L1G81KA(2U)` (3.3V 1Gb parallel, 48 pin
      TSOPI / 63 ball BGA). None of the ESMT files mentions it. The 1Gb datasheets found
      are for other generations: F59L1G81A, F59L1G81LA (2Y), F59L1G81LB/MB (2M).
    - **Removed** (no datasheet found): `F59L8G81KSA(2R)` (3.3V 8Gb parallel, 48 pin
      TSOPI / 63 ball BGA). The 1.8V sibling `F59D8G81KSA(2R)` has a datasheet, but it
      doesn't cover the 3.3V part.
- **Etron Technology:** density, part number, speed (→ `spi_max_clock_mhz`), Vdd
  (nominal) and package. Grade and the MOQ/SPQ packing quantities aren't used.
  - **Datasheets:** 14 Etron SPI NAND datasheets were uploaded to `datasheets/`
    (`EM7…-SPI-NAND-Flash_Rev-….pdf`). Several cover more than one model, e.g.
    `EM73CDEF044VC…` (four densities) and `EM738F044VCA…` (3.3 V and 1.8 V).
    - **Matching:** their ordering tables name 24 of the 26 parts on the etron.com list,
      and each is matched automatically to its datasheet.
    - **No new models:** the tables list only the `-H` LGA-8 parts already listed.
    - **More uploads:** seven more Etron files were uploaded later. They are other
      editions, or byte-identical copies, of the datasheets above:
      - `EM73DEVC-SPI-NAND-Flash_Rev-1.03.pdf` and `EM73D044VC-H.pdf`;
      - `EM73C044VCG-SPI-NAND-Flash_Rev-1.2.pdf` and `…_Rev-1.1-1.pdf`;
      - `EM73C044VCF-SPI-NAND-Flash-Promotion_Rev-1.01.pdf`;
      - `EM73D044VCS-H.pdf`;
      - `EM73C044VCF-H.pdf`, a copy of the Rev 1.03 datasheet.

      They name only parts already matched and add none. So does `EM73E044VCG-H.pdf`,
      a further edition of the combined EM73D044VCO/VCR and EM73E044VCE/VCG datasheet.
    - **Removed** (no datasheet found): `EM73C044VCD-H` (1Gb, LGA-8) and `EM73D044VCG-H`
      (2Gb, LGA-8). None of the Etron files mentions either. Every remaining Etron part
      has a datasheet.
- **Eon:** part numbers only.
- **GigaDevice:**
  - density, bus width, package list, and SPI clock;
  - page size: parallel parts also give the spare size (`2K+128B`); SPI parts give the
    page size only (`2KB`);
  - `Sequential access time` goes into `t_rc_ns`.
- **ISSI:**
  - density, bus width, package list, and SPI clock;
  - `Sequential read speed (ns)` goes into `t_rc_ns`;
  - an entry like `IS34ML04G088/168` names two parts, the x8 `IS34ML04G088` and the
    x16 `IS34ML04G168`, so it becomes two rows.
- **Longsys:**
  - The page's product parameter table gives series, cell type, capacity, package and
    size, interface, Vcc range and P/N. A second table on the page (compatible
    platforms) isn't used.
  - Some part numbers have ` (R)` after them, such as `F35SQA512M-WWT (R)`. The page
    doesn't say what it means, so it is dropped and the part is recorded as
    `F35SQA512M-WWT`.
  - **FORESEE datasheets** (7 files in `datasheets/`; FORESEE is a Longsys brand). There
    is one datasheet per device: F35SQA512M, F35UQA512M, F35SQA001G, F35UQA001G, F35SQA002G,
    F35UQA002G and F35SQB004G (Rev 1.0–1.3). Each has a `Product List` table of orderable
    parts and a `Marketing Part Numbering Chart`:
    - package W = 8-WSON (8x6), V = 8-WSON (6x5);
    - temperature W = −40~85 °C, A = −40~105 °C, 3 / 2 = AEC-Q100 Grade 3 / 2;
    - packing T = Tray, R = Tape & Reel.

    The codes each chart lists differ by device. For example, the F35SQA001G and
    F35UQA001G charts have only package W.
    - **Matched:** 7 parts are named in the tables and matched automatically:
      - `F35SQA512M-WWT/-VWT`, `F35UQA512M-WWR`;
      - `F35SQA001G-WWT`, `F35UQA001G-WWR`;
      - `F35SQA002G-WWT`, `F35SQB004G-WWT`.
    - **Confirmed by hand** from the device's own chart (`TODO/stage1/check_unsure.csv`):
      - `F35UQA001G-W2R`: W, temp 2, R are all in its chart;
      - `F35UQA512M-VWR`: V, W, R are all in its chart.
    - **Rejected** (code not in that device's chart):
      - `F35SQA001G-VWT` and `F35UQA001G-VWR`: no package V. Both were later removed
        (no datasheet found).
      - `F35UQA002G-WWR`: no packing R. It was later removed (no datasheet found).
    - **Added** (15 parts in the tables but not on longsys.com):
      - `F35SQA512M-WWR/-WAT/-VAT`, `F35UQA512M-WWT/-WAT/-VWT/-VAT`;
      - `F35SQA001G-WWR/-WAT`, `F35UQA001G-WWT/-WAT`;
      - `F35SQA002G-WAT`, `F35UQA002G-WWT/-WAT`;
      - `F35SQB004G-WAT`.

      Values from the table row: density, Vcc range, package (W → WSON 8x6mm, V →
      WSON 6x5mm, as the table writes it), SPI, SLC (the title says serial SLC NAND). Read by
      `longsys_from_datasheets()` in `build_database.py`.
    - **F35UQB004G** (`-WWT`, `-W2R`): no datasheet. It is named only in a 2-page FORESEE
      product brief (`Lexar__F35UQB004G-WWT__9e3140.pdf`). Both were removed.
    - **Removed** (no datasheet found): `F35SQA001G-VWT`, `F35UQA001G-VWR`,
      `F35UQB004G-WWT`, `F35UQA002G-WWR` and `F35UQB004G-W2R`, all from the longsys.com
      list. Every remaining Longsys part has a datasheet.
- **Macronix:**
  - The 15 saved pages are named by family, voltage and density (e.g. `SLC NAND Flash …
    3V1Gb`), but each page holds the whole family: one table per density tab, for both
    3V and 1.8V. So the pages overlap. All of them are read, each part is kept once, and
    the script checks that a part listed on several pages has the same values on each.
  - Some pages were saved with `Not Recommended Products` expanded, which adds those
    parts to the tables. Those parts are included, so the result is the union of all
    pages: 24 parallel SLC parts (MX30LF, MX30UF, MX60LF, MX60UF) and 19 serial (SPI)
    parts (MX35LF, MX35UF).
  - The tables have no density column. The density comes from the tab the table sits under
    (`3V SLC NAND Flash | 8Gb | 4Gb | 2Gb | 1Gb`, tables in the same order). The script
    checks it against the density in each part's datasheet file name
    (e.g. `MX30LF4G28AD, 3V, 4Gb, v1.3.pdf`). Every part with a datasheet link matches.
  - Used: part number, Vcc range → `vcc_min_v`/`vcc_max_v`, cell type, page size
    (`2KB` → 2048; no spare size is given), bus width, sequential read speed →
    `t_rc_ns` (parallel), frequency → `spi_max_clock_mhz` and its `(x1, x2, x4)` →
    `bus_width` (serial), and the package list.
  - `MX35LF1GE4AB Z4IG` is listed by Macronix as its own part, with the space, and is kept
    as written.
  - The pages also link each part's datasheet PDF. These links aren't recorded yet,
    since there is a `datasheet_file` column (in `device_to_datasheet.csv`) but no URL column.
- **Micron:**
  - capacity, bus width, cell type (SLC/MLC/TLC/QLC), and package (pin count, package
    type and dimensions; `die` for bare-die parts).
  - Micron's `I/O voltage` is a nominal value, so it isn't recorded.
  - One TLC part (`MT29F512G08EBHAFJ4-3ITF:A`) is listed as `64GB`. That was read as
    gigabytes (= 512 Gb), which matches the part number. The part was later removed (no
    datasheet found; see below).
  - **Parts added from datasheets** (21 parts, none of them in Micron's catalog).
    - **How the datasheets were found:** a Google search led to Micron datasheets
      hosted by Mouser and DigiKey. Some of those links were broken, so the file names
      were searched for on Google and DuckDuckGo. That search found some of those
      datasheets, and more PDFs. They are saved in `datasheets/`.
    - **Found in other devices' datasheets:** most of these models weren't looked up
      themselves. A Micron datasheet covers a whole family, and these were found in a
      datasheet that was looked up for another device.
    - **Duplicate uploads:** four of the seven uploaded files were byte-identical copies
      of files already in `datasheets/`: `M79A_2GB.pdf`, `m79a-2gb-nand-spi-auto.pdf`,
      `MICT-S-A0017744037-1.pdf` and `m73a-32gb-64gb-128gb-256gb-asyncsync-nand.pdf`.
      They were checked all the same.

    | Datasheet (file) | Looked up for | Models found and added |
    |---|---|---|
    | M73A 32Gb–256Gb Async/Sync NAND (SLC), Rev. K 8/21 (`m73a-32gb-64gb-128gb-256gb-asyncsync-nand.pdf`) | the M73A family (catalog parts such as `MT29F128G08AJAAAWP-ITZ:A`) | `MT29F128G08AKAAAC5`, `MT29F128G08AKCABH2`, `MT29F128G08AMAAAC5`, `MT29F128G08AMCABH2`, `MT29F128G08AMCABJ2`, `MT29F256G08AUAAAC5`, `MT29F256G08AUCABJ3`, `MT29F64G08AECABJ1` |
    | L73A 32Gb–256Gb Async/Sync NAND (MLC), Rev. D 12/11 (`MT29F32G08CBACA.pdf`) | MT29F32G08CBACA | `MT29F32G08CBACAWP`, `MT29F64G08CEACAD1`, `MT29F64G08CFACAWP`, `MT29F64G08CFACBWP`, `MT29F64G08CECCBH1`, `MT29F128G08CXACAD1`, `MT29F128G08CKCCBH2`, `MT29F256G08CUCCBH3` |
    | M79A 2Gb 3.3V SPI NAND, Rev. H 03/2025 (`m79a-2gb-3v-nand-spi.pdf`) | MT29F2G01ABAGDWB / D12 (in the catalog) | `MT29F2G01ABAGDSF` |
    | M79A 2Gb 1.8V SPI NAND, Rev. G 04/22 (`M79A_2GB.pdf`) | MT29F2G01ABBGDWB (in the catalog) | `MT29F2G01ABBGDSF` |
    | M79A 2Gb SPI NAND automotive, Rev. N 04/2025 (`m79a-2gb-nand-spi-auto.pdf`) | the AAT parts in the catalog | `MT29F2G01ABAGDSF-AAT:G`, `MT29F2G01ABAGD12-AUT:G`, `MT29F2G01ABBGD12-AUT:G` |

    - **Part numbers:** each model is recorded as the datasheet names it.
      - The parallel and the non-automotive SPI datasheets name devices by model
        number plus package code (e.g. `MT29F128G08AKAAAC5`, in the ONFI parameter-page
        tables and the title). These have no speed, temperature or revision code,
        unlike the catalog's orderable numbers.
      - The automotive SPI datasheet gives full orderable numbers in its title.
      - A model is added only if no database part starts with its number. For
        example, `MT29F256G08AUCABH3` is already covered by the catalog's
        `MT29F256G08AUCABH3-10ITZ:A`, so it isn't added again.
    - **Values:** decoded with the datasheet's own part-numbering chart. Each code's
      meaning was checked to be in that datasheet's text. The values are:
      - density;
      - bus width (x8; SPI x1, as in the catalog);
      - cell type (level A = SLC, C = MLC);
      - package (package-code table, written as the chart gives it, e.g. `100-ball TBGA 12mm x 18mm x 1.2mm`);
      - Vcc and VccQ (voltage code A = 3.3 V core and I/O; C = 3.3 V core, 1.8 V I/O;
        SPI: A = 3.3 V, B = 1.8 V);
      - for parallel parts, `ce_count` and `luns_per_ce`, from the classification
        table (dies and CE#; e.g. K = 4 dies, 2 CE#).
    - **Package wording for code SF:** the 3.3 V and 1.8 V SPI datasheets say `16-pin SOP (300 mils)`, while the automotive one says `16-ball SOIC (10.3mm x 10.3mm x 2.65mm)`. Each part takes the wording of the datasheet it was added from.
    - **Read by** `micron_from_datasheets()` in `build_database.py`. In
      `device_to_datasheet.csv` these parts show "source datasheet (the part was added
      from it)".
  - **More parts added from datasheets on alldatasheet.com** (14 parts).
    - **How they were found:** DuckDuckGo and Google searches for models already in the
      database led to alldatasheet.com listings. The datasheets were saved in
      `datasheets/`.
    - **Found in other devices' datasheets:** as before, these models were found in
      datasheets looked up for other devices of the same family.
    - **Duplicate uploads:**
      - `MT29F8G08ADADAH4D.PDF` was uploaded ten times (`-1` to `-9`), and
        `MT29F2G16AADWPDTR.PDF` twice.
      - `MT29.pdf` is a byte-identical copy of a file already in `datasheets/`.

    | Datasheet (file) | Looked up for | Models found and added |
    |---|---|---|
    | M60A 4Gb/8Gb/16Gb x8/x16, Rev. N 10/12 (`MT29F8G08ADADAH4D.PDF`) | MT29F8G08ADADAH4 (in the catalog) | `MT29F4G16ABADAWP`, `MT29F4G16ABADAH4`, `MT29F4G16ABBDAHC`, `MT29F8G08ADBDAH4`, `MT29F8G16ADADAH4`, `MT29F8G16ADBDAH4`, `MT29F16G08AJADAWP` |
    | M59A 2Gb x8/x16, Rev. A 8/08 (`MT29F2G16AADWPDTR.PDF`) | MT29F2G16AADWP (as the file is named) | `MT29F2G08AAD`, `MT29F2G16AAD`, `MT29F2G08ABD`, `MT29F2G16ABD` |
    | M40A 4Gb/8Gb/16Gb x8, Rev. B 2/07 (`MT29.pdf`) | MT29F4G08AAA (in the database from the support list) | `MT29F8G08BAA`, `MT29F8G08DAA`, `MT29F16G08FAA` |

    - **No new models:**
      - `m70a-4gb-3v-nand-spi.pdf` (M70A 4Gb SPI): both its devices are already in the
        catalog.
      - `MICT-S-A0030147335-1.pdf` (M70A 4Gb x8 parallel, Rev. F 04/23): its devices
        are already in the catalog too. It also mentions `MT29F4G16ABAFAWP`, but only
        in its revision history, which says the part was later removed. So it isn't
        covered and wasn't added.
    - **Not added from M60A:**
      - `MT29F4G08ABBDAWP` and `MT29F4G16ABBDAWP`: the revision history says `Removed part numbers`.
      - The eight "…DA3W" names in the ONFI parameter-page table (e.g.
        `MT29F4G08ABBDA3W`): "3W" isn't in the datasheet's package-code list (WP, H4,
        HC), so their package can't be decoded. Their devices are covered by the
        WP/H4/HC versions.
    - **Part numbers:** as the datasheet names them. M60A names package versions (WP =
      48-pin TSOP 1, H4 = 63-ball VFBGA 9 x 11 x 1.0mm, HC = 63-ball VFBGA 10.5 x 13 x
      1.0mm). M59A and M40A name only base devices in their titles, so those rows have
      no package.
    - **Values:** decoded with each datasheet's part-numbering chart, as above:
      - density;
      - bus width;
      - Vcc (A = 3.3 V, B = 1.8 V; for M59A the ID table also gives the density, width and voltage);
      - `ce_count` and `luns_per_ce` from the classification (e.g. M40A: B = 2 dies /
        1 CE#, D = 2 / 2, F = 4 / 2);
      - SLC (stated in the features).
    - **Covered parts aren't added:** a model is skipped when a catalog part or a
      support-list part already starts with its number. For example,
      `MT29F4G08AAA` keeps its support-list row.
  - **Search for MT29F2T08EELCHD4** (no new devices; the part was removed).
    - **The search:** a Google search for "MT29F2T08EELCHD4 datasheet pdf" turned up
      five Micron datasheets, saved in `datasheets/`. None of them, and no other file in
      `datasheets/`, mentions MT29F2T08EELCHD4.
    - **What the five files are:**
      - `MT29F2G08ABAGAH4.pdf`: M79A 2Gb automotive parallel, Rev. F 03/20.
      - `MT29F2G(08,16)AAD,ABD.pdf`: M59A 2Gb, Rev. A 8/08.
      - `n48r-media-die-nand-datasheet.pdf`: N48R 1Tb QLC media die, Rev. E 03/25/2022.
      - `micron_technology_micts04808-1-1759201.pdf`: L73A, Rev. D 12/11.
      - `mt29fxg08xaa.pdf`: M40A, a third copy of that datasheet.
    - **No new devices:** every part they name is already in the database.
      - `MT29F32G08CBACAWP-Z:C` appears only on a Mouser page appended to the L73A file,
        which is skipped, and its base model is already in the database.
    - **N48R die, linked by hand:** the datasheet's ordering table gives product
      MT29F1T08GBLCE, die database N48R, form 3W, testing C1 and features -M. Joined,
      that is the catalog die part `MT29F1T08GBLCEN48R3WC1-M`. It is confirmed by hand
      in `TODO/stage1/check_unsure.csv`.
      - `MT29F1T08GBLCEN48R3WC1-R` was first marked "no", because the table lists only
        -M. It was later removed (no datasheet found).
    - **Removed** (no datasheet found): `MT29F2T08EELCHD4-R:C` and
      `MT29F2T08EELCHD4-T:C`, the two catalog parts of MT29F2T08EELCHD4 (2Tb TLC,
      154-ball VFBGA).
  - **Removed** (no datasheet found): `MT29F8T08GULDHD5-R:D` and `MT29F8T08GULDHD5-T:D`,
    the two catalog parts of MT29F8T08GULDHD5 (8Tb QLC). No file in `datasheets/`
    mentions it.
  - **Removed** (no datasheet found): `MT29F8T08GLLBHL4-36QA:B`, the only catalog part
    of MT29F8T08GLLBHL4 (8Tb QLC). No file in `datasheets/` mentions it.
  - **Removed** (no datasheet found): `MT29F4T08EULEEM4-T:E`, the only catalog part of
    MT29F4T08EULEEM4 (4Tb TLC, LBGA 12 x 18 mm). No file in `datasheets/` mentions it.
  - **Search for MT29F4T08EULEEM4-T:E, after its removal** (1 part added):
    - **The search:** a Google search for MT29F4T08EULEEM4-T:E led to a Mouser page.
      Searching DuckDuckGo for the datasheet named there found
      `datasheets/b47t-media-die-512gb-addendum.pdf`: `NAND Flash Die – Media Addendum, B47T 512Gb 300mm TLC`, Rev. C (01/14/2022).
    - **It doesn't cover MT29F4T08EULEEM4**, which stays removed.
    - **Added:** the die part in its ordering table, given as separate fields (product
      MT29F512G08EBLKE, die database B47T, form 3W wafer, testing C1, features -M).
      Joined, as Micron's catalog writes die parts, that is
      `MT29F512G08EBLKEB47T3WC1-M`. The catalog has only the `-F` version.
      - Values from the addendum: x8, TLC, 16,384 + 1,968-byte page, 2,224 blocks,
        Vcc 2.35–3.6 V (at the package ball), 512 Gb; package "die".
    - **Removed:** the catalog's `MT29F512G08EBLKEB47T3WC1-F`. The addendum's ordering
      table lists only features -M and never says what "-F" is, so it doesn't cover the
      -F die. No other datasheet was found, so at the user's decision it was removed.
    - **Not added:** the 2- and 4-die stack names in the ONFI parameter-page tables
      (`MT29F1T08EDLKE`, `MT29F2T08EHLKE`, `MT29F4T08EHLKE` and three "…LGE" variants).
      The addendum doesn't describe them and has no part-numbering chart to decode them.
  - **Removed** (no datasheet found): `MT29F128G08CBCEBL05B3WC1-M`, a catalog die part
    (MLC, 128Gb, die database L05B). No file in `datasheets/` mentions it. A Google
    search for "l05b-media-die-128g-nand-datasheet.pdf" didn't find the datasheet either.
  - **Removed** (no datasheet found): `MT29F1T08GBLCEJ4:C`, the packaged J4 version of
    MT29F1T08GBLCE (1Tb QLC). No file in `datasheets/` mentions it. The N48R
    media-die datasheet covers only the die part `MT29F1T08GBLCEN48R3WC1-M`, which is
    kept.
  - **Removed** (no datasheet found): `MT29F2T08GELDHD4-M:D`, `-R:D` and `-T:D`, all
    three catalog variants of MT29F2T08GELDHD4 (2Tb QLC). No file in `datasheets/`
    mentions it.
  - **Removed** (no datasheet found): `MT29F16G08ABECBM72A3WC1L`, a catalog die part
    (M72A, SLC, 16Gb). No file in `datasheets/` mentions it. The M72A automotive
    datasheet in `datasheets/` covers only packaged parts.
  - **Removed** (no datasheet found): `MT29F16T08EWLCHD6-R:C` and `-T:C`, both catalog
    variants of MT29F16T08EWLCHD6 (16Tb TLC, 154-ball LFBGA). No file in `datasheets/`
    mentions it.
  - **Removed** (no datasheet found): `MT29F2T08EMLEEJ4-R:E` and `-T:E`, both catalog
    variants of MT29F2T08EMLEEJ4 (2Tb TLC, VBGA 12 x 18 mm). No file in `datasheets/`
    mentions it.
  - **Removed** (no datasheet found): `MT29F32G08CBCCBL73A3WC1L`, a catalog die part (L73A,
    MLC, 32Gb). No file in `datasheets/` mentions it. The L73A datasheet covers only
    packaged parts, and doesn't name MT29F32G08CBCCB at all.
  - **Removed** (no datasheet found): `MT29F2G01ABBGDM79A3WC1L`, a catalog die part (M79A
    1.8 V SPI, SLC, 2Gb). No file in `datasheets/` mentions it. The M79A SPI datasheets
    cover only packaged parts.
  - **Removed** (no datasheet found): `MT29F2G01ABAGDM79A3WC1L`, the 3.3 V M79A SPI die
    part (SLC, 2Gb). Like its 1.8 V sibling, no file in `datasheets/` mentions it.
  - **Removed** (no datasheet found): `MT29F2T08GELCEJ4:C`, the only catalog part of
    MT29F2T08GELCEJ4 (2Tb QLC). No file in `datasheets/` mentions it.
  - **Removed** (no datasheet found): `MT29F4G01ABBFDWB-IT:F` (M70A 4Gb 1.8V SPI, 8-pin
    U-PDFN). The M70A 4Gb SPI datasheets found cover the 3.3 V parts and the automotive
    parts only. The part is named only in Alliance Memory's selection guide, as a
    cross-reference.
  - **Two more datasheets** (3 parts added, 1 removed):
    - **`MICTS06228-1.pdf`:** M60A 4Gb/8Gb/16Gb, Rev. Q 04/14, a newer edition of the
      Rev. N used above. It adds no models. Its only unfamiliar names are the same as
      before: the "…3W" parameter-page names, and the two parts its revision history
      lists as removed.
    - **`MT29F4G08ABADAWP-AATX_D.pdf`:** despite its name, this is Micron's older M29B `2, 4, 8Gb: x8/x16 Multiplexed NAND Flash Memory`, Rev. I 1/06. It is the same edition
      as `Micron__NAND_Flash_Memory__95a187.pdf`.
      - It ends with a Mouser page listing dozens of current Micron orderable numbers;
        that page is skipped (see Distributor pages).
      - Its title names five devices. `MT29F4G08BABWP` and `MT29F8G08FABWP` were already in
        the database. The other three were added: `MT29F2G08AABWP`, `MT29F2G16AABWP` and
        `MT29F4G16BABWP`. The support list's base number `MT29F2G08AAB` stays as it is.
      - Values from its part-numbering chart: density, bus width, Vcc 2.7–3.6 V (voltage
        A), package WP = 48-pin TSOP I (lead-free), and `ce_count` / `luns_per_ce` from
        the classification (A = 1 die/1 CE#, B = 2/1).
      - `cell_type` stays empty: this old datasheet doesn't state it.
    - **Removed** (no datasheet found): `MT29F32G08ABEABM73A3WC1L` (M73A die, SLC, 32Gb).
      Neither file, nor any other file, names the M73A die. The M73A datasheets cover only
      packaged parts.
  - **Removed** (no datasheet found): `MT29F4T08EMLCHD4-R:C` and `-T:C`, both catalog
    variants of MT29F4T08EMLCHD4 (4Tb TLC, 154-ball VFBGA). No file in `datasheets/`
    mentions it.
  - **Removed** (no datasheet found): `MT29F8T08GULCEM4:C`, the only catalog part of
    MT29F8T08GULCEM4 (8Tb QLC). No file in `datasheets/` mentions it.
  - **Removed** (no datasheet found): `MT29F8T08EULCHD5-R:C` and `-T:C`, both catalog
    variants of MT29F8T08EULCHD5 (8Tb TLC, 154-ball LFBGA). No file in `datasheets/`
    mentions it.
  - **Removed** (no datasheet found): `MT29F1T08GBLDHN58R3WC1-M` and `-R`, both catalog
    variants of the N58R die MT29F1T08GBLDH (1Tb QLC). No file in `datasheets/`
    mentions them. The N48R media-die datasheet covers a different die
    (MT29F1T08GBLCE).
  - **Removed** (no datasheet found): `MT29F256G08EBHBFB16C3WC1-F` and `-R`, both catalog
    variants of the B16C die MT29F256G08EBHBF (256Gb TLC). No file in `datasheets/`
    mentions them.
  - **Removed** (no datasheet found): `MT29F4T08GMLDHD4-R:D` and `-T:D`, both catalog
    variants of MT29F4T08GMLDHD4 (4Tb QLC). No file in `datasheets/` mentions it.
  - **Removed** (no datasheet found): `MT29F16T08GWLCEM5:C` and `MT29F16T08GWLDHD8-R:D`,
    the only catalog parts of MT29F16T08GWLCEM5 and MT29F16T08GWLDHD8 (16Tb QLC each).
    No file in `datasheets/` mentions either.
  - **Removed** (no datasheet found): `MT29F8T08EWLEEM5-T:E`, the only catalog part of
    MT29F8T08EWLEEM5 (8Tb TLC, LBGA 12 x 18 mm). No file in `datasheets/` mentions it.
  - **Removed** (no datasheet found): `MT29F512G08EBLEEJ4-T:E`, the only catalog part of
    MT29F512G08EBLEEJ4 (512Gb TLC, VBGA 12 x 18 mm). No file in `datasheets/` mentions it.
  - **Search for "MT29F512G08EBLEEJ4-T pdf"** (1 part added): it found
    `datasheets/DOC022387567.pdf`, the M70A 4Gb/8Gb SPI automotive datasheet, Rev. I
    4/2022. It is a byte-identical copy of `Micron__MICT-S-A0015861608-1__bd545a.pdf`.
    - **No help for the searched part:** it doesn't mention MT29F512G08EBLEEJ4, which
      stays removed.
    - **Added:** its title names six full orderable numbers. Five were already in the
      catalog. The sixth, `MT29F4G01ABAFD12-AUT:F`, was added: SPI, x1, SLC, 24-ball TBGA
      6x8x1.2mm, 3.3 V (voltage code A), automotive −40 to +125 °C (AUT), 4 Gb. Each code
      was checked in the datasheet's chart.
  - **Removed** (no datasheet found): `MT29F512G08EBLEEB47R3WC1-R` (a B47R die part, 512Gb
    TLC) and `MT29F512G08EBHBFJ4-R:B` (512Gb TLC, VBGA 12 x 18 mm). No file in
    `datasheets/` mentions either.
  - **Removed** (no datasheet found): `MT29F512G08EBHAFJ4-3ITF:A` (512Gb TLC, VBGA 12 x 18
    mm; the part the catalog lists as "64GB"). No file in `datasheets/` mentions it.
  - **Removed** (no datasheet found): `MT29F4T08GMLCEJ4:C` (4Tb QLC) and
    `MT29F4T08GELBHL4-36QA:B` (QLC; the catalog gives 8Tb), the only catalog parts of
    each. No file in `datasheets/` mentions either.
  - **Removed** (no datasheet found): `MT29F1G01ABBFDWB-IT:F` (M78A 1Gb 1.8V SPI, 8-pin
    U-PDFN). The M78A 1Gb datasheets found cover only the 3.3 V SPI parts, the
    automotive SPI parts and the parallel parts; none names MT29F1G01ABBFDWB.
  - **Removed** (no datasheet found): `MT29F1T08GBLCEN48R3WC1-R` (N48R die, 1Tb QLC). The
    N48R media-die datasheet lists only features -M. Its `-M` sibling is linked to that
    datasheet and kept.
  - **Removed** (no datasheet found): `MT29F1T08EBLCHD4-R:C` and `-T:C` (1Tb TLC, 154-ball
    VFBGA), and `MT29F1T08EELEEJ4-R:E` and `-T:E` (1Tb TLC, VBGA 12 x 18 mm). These are
    all catalog variants of the two devices. No file in `datasheets/` mentions either.
  - **Removed** (no datasheet found): `MT29F256G08EBCCGB16E3WC1-M` (B16E die, 256Gb TLC).
    A Google search for "b16e-media-die-256gb-nand.pdf" found only an unrelated ST
    datasheet (see STMicroelectronics), and no file in `datasheets/` mentions the die.
  - **Search for MT29F32G08ABEABM73A3WC1L, and the M62B datasheet** (11 parts added).
    - **The search:** a Google search for MT29F32G08ABEABM73A3WC1L, an M73A die part in
      the catalog, led to a Mouser page. The datasheet named there was searched for, and
      `datasheets/micron_technology_micts06235-1-1759187.pdf` was found.
    - **It doesn't cover the die part:** the file is the M73A datasheet, Rev. H 2/14, an
      older edition of the Rev. K already used. It names only packaged parts (ABAAA,
      ABCAB …), never ABEAB or an M73A die number. So the die part keeps no datasheet,
      and the file adds no models.
      - `MT29F32G08ABAAAWP-Z:A` appears only on a Mouser page appended to the file, which
        is skipped.
    - **M62B, added:** found through a Google search for "m73a-die-32gb-nand.pdf",
      looking for the M73A die datasheet. The results linked to the M62B datasheet,
      hosted on octopart.com. It is
      `M62B_16Gb_32Gb_64Gb_128Gb_AsyncSync_NAND.pdf`, `16Gb, 32Gb, 64Gb, 128Gb Asynchronous/Synchronous NAND` (SLC), Rev. E 3/10, a family that wasn't in the
      database. Its 11 package-level models, all in no other source:
      - `MT29F16G08ABABAWP`, `MT29F16G08ABCBBH1`;
      - `MT29F32G08AFABAWP`, `MT29F32G08AECBBH1`;
      - `MT29F64G08AJABAWP`, `MT29F64G08AKABAC5`, `MT29F64G08AKCBBH2`,
        `MT29F64G08AMABAC5`, `MT29F64G08AMCBBH2`;
      - `MT29F128G08AUABAC5`, `MT29F128G08AUCBBH3`.

      They are decoded with its part-numbering chart, like the M73A models: package
      code, classification (dies / CE#), and voltage A (3.3 V I/O) or C (1.8 V I/O).
  - **M78A 1Gb searches** (3 parts added, 1 linked).
    - **Search for MT29F1G01ABAFDWB-IT:** found `m78a-1gb-spi-auto.pdf`, the M78A 1Gb SPI
      automotive datasheet, Rev. J 10/2023. It is a byte-identical copy of
      `Micron__m78a-1gb-spi-auto__83c8fb.pdf`, which was already in `datasheets/`.
      - Its title names `MT29F1G01ABAFD12-AAT:F`, which wasn't in the catalog. It was
        added: SPI, x1, SLC, 24-ball TBGA 6x8x1.2mm, 3.3 V (voltage code A), 1 Gb.
      - It names only automotive (AAT/AUT) parts, so it doesn't cover the industrial
        `MT29F1G01ABAFDWB-IT:F`.
    - **`496e6e0a4b917a5db9447ed88bb4ba52.pdf`** (uploaded for MT29F1G01ABAFDWB): the M78A
      1Gb 3.3V SPI datasheet, Rev. H 02/22. Its title names `MT29F1G01ABAFDSF`,
      `MT29F1G01ABAFD12` and `MT29F1G01ABAFDWB`.
      - `MT29F1G01ABAFDWB-IT:F` was confirmed by hand from its part-numbering chart: IT =
        Industrial, WB = 8-pin U-PDFN 8x6, and design revision ":F" as in the chart's
        example (the device's own feature set is F too).
      - It adds no new devices.
    - **Search for "MT29F1G01ABBFDWB pdf":** found `m78a-1gb-embedded.pdf`, the M78A 1Gb x8
      parallel NAND with ECC on, Rev. F 10/2021. It is a byte-identical copy of
      `Micron__m78a-1gb-embedded__8429ef.pdf`.
      - It is a parallel datasheet, so it doesn't cover the SPI `MT29F1G01ABBFDWB-IT:F`.
        That part was later removed (no datasheet found).
      - Its title gives three full orderable numbers. Two weren't in the catalog and were
        added: `MT29F1G08ABAFAWP-ITE:F` (48-pin TSOP Type 1) and `MT29F1G08ABAFAH4-ITE:F`
        (63-ball VFBGA 9x11x1.0mm). Both are x8, SLC, 3.3 V and 1 Gb, and every code was
        checked in its chart (IT = Industrial, E = Internal ECC enabled by default,
        F = Design Revision F).
    - **One more file, no new models:** `m79a_2gb_embedded_nand_ecc_off.pdf` (M79A 2Gb x8
      parallel NAND, ECC off) was found in a search for Micron NAND devices, on NXP's
      community website:
      https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/imx-processors/156808/3/m79a_2gb_embedded_nand_ecc_off.pdf
      All three parts it names (`MT29F2G08ABAGAWP-IT:G`, `MT29F2G08ABAGAH4-IT:G`,
      `MT29F2G08ABBGAH4-IT:G`) are already in Micron's catalog, so it adds none.
- **Numonyx:**
  - Source: the datasheet `NAND01G-B2B, NAND02G-B2C: 1-Gbit, 2-Gbit, 2112-byte/1056-word page, 1.8 V/3 V, NAND flash memory`, Rev 5 of 14-Apr-2008. It was found through a
    Google search, which led to a copy of the datasheet hosted by DigiKey. No listing
    from a Numonyx website was used (Numonyx no longer exists).
  - As with ST, this is a full datasheet, and `datasheet_file` and `datasheet_rev` are
    set for these parts.
  - **Parts:** the 8 part numbers in `parts_from_datasheet.txt`, copied from the
    datasheet's Table 1 (device summary). The family references `NAND01G-B2B` and
    `NAND02G-B2C` aren't parts.
  - **x16 parts:** the datasheet says the x16 organization is offered only in MCP products. The four x16 parts are included, because the datasheet lists them, but
    their `package` is empty: no standalone package is given for them.
  - **Geometry:** from the features list: pages of 2048+64 bytes (x16: 1024+32 words,
    recorded in bytes as 2048+64), blocks of 128K+4K bytes, so 64 pages per block.
    `block_count` is the maximum number of valid blocks in Table 4 (1024 / 2048).
  - **Vcc:** from the ordering scheme (Table 29): R = 1.7 to 1.95 V, W = 2.7 to 3.6 V.
  - **Timings:** `t_r_us` and `t_rc_ns` from Table 25 (AC characteristics): read busy
    time tR, max 25 µs; read cycle time tRC, min 50 ns (1.8 V) or 30 ns (3 V).
    `t_prog_us` and `t_bers_ms` from Table 18 (typical): 200 µs and 2 ms. These are the
    same conventions as for ST.
  - **ID bytes:** all four bytes of Table 14 (electronic signature), e.g. `20 A1 80 15`.
    - Table 14 misprints one part as `NAND02GW42C`; it is matched to `NAND02GW4B2C`.
    - The x16 manufacturer code is given as the 16-bit word `0020h`; the low byte is
      recorded.
    - Byte 4 was decoded with Table 16 as a check. Page size, spare size, block size,
      bus width and read cycle time all agree with the other tables.
  - **Cell type:** SLC. The datasheet doesn't use the word, but ID byte 3 (`80h`)
    decodes, using Table 15, to a 2-level (SLC) cell.
  - **Packages** (x8, from Table 29): TSOP48 12x20mm for both; VFBGA63 9x11x1mm for
    1 Gbit and VFBGA63 9.5x12x1mm for 2 Gbit, as the table's footnotes say.
  - **Product line card** (`NAND02GW3B2DN6E.PDF`, 41 parts):
    - A two-page Numonyx product line card for its NAND flash (2009, document
      108104-004) that came up in a Google search. It isn't a
      datasheet, so `datasheet_file` and `datasheet_rev` stay empty for its parts.
    - It is one table of orderable part numbers, from 128 Mb to 32 Gb: density, NAND
      family, voltage (nominal, not recorded), bus width, package type and dimension.
      Known Good Die and Bare Die parts are included; their package is recorded as
      `Known Good Die` or `Bare Die`.
    - **OneNAND is excluded:** 6 parts (e.g. `NAND02GR4E0AZA6E`) are OneNAND™, NAND with
      a built-in controller and buffer behind a NOR-like interface. Like eMMC, it isn't
      raw NAND.
    - Some rows are repeated (e.g. `NAND01GR3B2CDI6`, and two OneNAND parts). Repeats
      are kept once; the script checks they're identical.
    - Cell type is SLC for all, from the family column (`SLC SP`, `SLC LP`, `SLC VLP`).
      Page size is filled only where the card states it: 4096 for `SLC VLP (4KB)`.
      "SP" and "LP" (small and large page) give no size.
    - `NAND512R4A2DDI6` is listed as 3.0 V, x8. In Numonyx part numbers R means 1.8 V
      and 4 means x16 (see the ordering scheme of the datasheet above), so the row
      contradicts itself, and its `bus_width` is left empty.
    - These parts don't overlap with the 8 datasheet parts: the line card lists other
      product versions (`NAND01GW3B2C…`, `NAND02GW3B2D…`).
  - **NAND08GW3C2A moved from ST to Numonyx, and NAND16GW3C4A added** (from
    `datasheets/NAND08GW3C2A.PDF`).
    - **Why it moved:** `NAND08GW3C2A` came from the NAND Flash Support List, whose maker
      column says ST. The user found its datasheet (`NAND08GW3C2A NUMONYX | Alldatasheet`, an alldatasheet.com copy), and it is Numonyx-branded: `NAND08GW3C2A, NAND16GW3C4A, 8/16 Gbit, 2112 byte page, 3 V supply, multilevel, multiplane, NAND Flash memory`, Rev 2 (January 2008); its revision history says `Applied Numonyx branding`. So the part is recorded under Numonyx. The correction is in
      `SUPPORT_LIST_VENDOR_FIX` in `build_database.py`, and the datasheet row replaces the
      list's.
    - **Device summary (Table 1):** two devices, `NAND08GW3C2A` (8 Gb) and
      `NAND16GW3C4A` (16 Gb, two 8 Gb dice). `NAND16GW3C4A` was added (in no other source).
      - The datasheet also says `NAND16GW3C2A` in page headers and one footnote. Its
        revision history says that name was changed to NAND16GW3C4A, so it isn't a
        separate device and isn't added.
      - `NAND16GZ3C4A` in the revision history is a typo and isn't added either.
    - **Values:**
      - x8; MLC (the datasheet calls it multilevel cell; ID byte 3 14h = 4-level cell);
      - 2048 + 64-byte page, 128 pages per block; block count = valid-blocks maximum
        (4,096 / 8,192);
      - VDD 2.7–3.6 V; random access 60 µs max, sequential access 25 ns min, page
        program 800 µs and block erase 2.5 ms typical;
      - packages TSOP48 12x20mm and ULGA52 12x17mm (both listed for both devices).
      - ID `20 D3 14 A5 6C` for NAND08GW3C2A. The table gives none for NAND16GW3C4A.
      - `ce_count` 2 for NAND16GW3C4A: device option "4" means 2 chip enables and 2
        ready/busy signals.
    - **Read by** `numonyx_from_datasheets()` in `build_database.py`.
- **SkyHigh:**
  - Each series page has a product datasheet table: part number, status, density,
    access time (→ `t_rc_ns`), packaging. The ML-3 and SPI pages also give page size.
    Rows that are an expanded list of datasheet files are skipped,
    as are the other tables (application notes, software, design models).
  - The part numbers are SkyHigh's base part numbers (`S34ML08G2`), without package or
    temperature codes.
  - `S34ML04G3` and `S34ML08G3` are each listed twice, once with a 2KB and once with a
    4KB page. They're kept once each, with `page_size_b` empty.
  - The SkyHigh S34 base numbers don't collide with the orderable Spansion S34 numbers
    from the Mouser catalog (`S34ML01G100TFI000`). Both are kept, each under its own
    vendor.
- **STMicroelectronics:**
  - Source: the datasheet `NAND128-A, NAND256-A, NAND512-A, NAND01G-A: 128 Mbit, 256 Mbit, 512 Mbit, 1 Gbit (x8/x16) 528 Byte/264 Word Page, 1.8V/3V, NAND Flash Memories`, revision 7.0 of 02-Jul-2004, marked `Preliminary Data`. It was found
    through a Google search, which led to a copy of the datasheet provided by DigiKey.
    No listing from ST's own website was used.
  - The datasheet link for `NAND01GW3B2A` (to NAND01G-B) comes from alldatasheet.com.
    See `Linked through an outside source` under Datasheets.
  - **A newer edition of the source datasheet:** `datasheets/NAND128-A.PDF`, `NAND128-A, NAND256-A, NAND512-A, NAND01G-A`, Rev 11.0 (25-Feb-2005), an alldatasheet.com copy.
    - **How it was found:** it turned up in a Google search for
      "b16e-media-die-256gb-nand.pdf", while looking for a datasheet for the Micron die
      `MT29F256G08EBCCGB16E3WC1-M`. It has nothing to do with that die.
    - **No changes:** it lists the same 16 ST parts as the Rev 7.0 source datasheet in
      `ST/`, without the `NAND1282R4A` misprint. So it adds no models. The ST parts keep
      the `ST/` copy, their source, as their datasheet.
  - **Part added from a datasheet** (1 part): `NAND04GA3C2A`.
    - **How:** the user uploaded the datasheet for `NAND04GW3C2A`
      (`datasheets/NAND04GA3C2A.PDF`, `NAND04GA3C2A, NAND04GW3C2A: 4Gbit, 2112 Byte Page, 3V, Multi-level NAND Flash Memory`, Rev 2, November 2006). It covers a
      second device, `NAND04GA3C2A`, which is in no listing, so it was added from this
      datasheet. `NAND04GW3C2A` itself was already in the database, from the NAND
      Flash Support List.
    - **The difference:** the two devices differ only in I/O voltage. NAND04GA3C2A has
      VDDQ 1.7–1.95 V; NAND04GW3C2A has VDDQ 2.7–3.6 V. This comes from the ordering
      scheme (code A = VDDQ 1.7–1.95 V) and Table 2.
    - **Read** by `st_from_datasheets()` in `build_database.py`, each value stated
      exactly once:
      - density, from the product list;
      - page + spare (2048 + 64), pages per block (128) and block count (2048, the
        valid-blocks maximum), checked against the density;
      - VDD 2.7–3.6 V and VDDQ 1.7–1.95 V;
      - bus width x8, cell type MLC (stated in the title) and package
        TSOP48 12x20mm;
      - ID `20 DC 84 25`, from Table 10. Byte 4 (25h) is printed once for both devices.
      - timings, as for the other ST parts: random access 60 µs max (→ `t_r_us`),
        sequential access 60 ns min (→ `t_rc_ns`), page program 800 µs typical and
        block erase 1.5 ms typical.
  - Unlike the other sources, this is a full datasheet, so more columns are filled in.
    `datasheet_file` and `datasheet_rev` are set for these parts.
  - **Parts:** from `from_NAND_datasheet.txt`, which lists the four family references
    (`NAND128-A` …) and 16 part numbers. The family references aren't parts and are
    skipped. The datasheet's Table 1 prints `NAND1282R4A`, and the text file copies it.
    Tables 2 and 12 and the ordering scheme all give `NAND128R4A`, so that name is used.
  - **Read from Table 2 (product description):** bus width, page size, block size and
    block count, Vdd range, random access (→ `t_r_us`), sequential access (→
    `t_rc_ns`), page program (→ `t_prog_us`) and block erase (→ `t_bers_ms`).
    - Page program and block erase are the datasheet's typical values; random access
      is the maximum; sequential access is the minimum cycle time.
    - x16 parts have 256+8-word pages, which are recorded in bytes (512+16), the same
      as the x8 parts.
    - The 512 Mbit parts appear twice in Table 2, as single-die and dual-die versions
      under the same part number, with different random access times (10 µs; 12/15 µs).
      Their `t_r_us` is left empty.
  - **Read from Table 12 (electronic signature):** manufacturer code 20h and the device
    code, recorded in `id_bytes` as `20 xx`. The datasheet gives the x16 codes as
    16-bit words (`0020h`, `0043h`); the low byte is recorded.
  - **Packages:** from Table 28 (ordering information scheme), which says which
    package applies to which density. For example, 1 Gbit comes in TSOP48 and TFBGA63.
  - Not stated in the datasheet, so left empty: cell type (SLC is not named), and the
    die/LUN count of the dual-die versions.
- **Spansion:**
  - Spansion is defunct (its flash business went to Cypress, now Infineon), so there
    is no Spansion website to collect a listing from. A distributor catalog is the source instead.
  - The file is a one-page Mouser catalog PDF, `SPANSION Flash Memory` (Mouser
    Electronics, September 2014). It's read with `pdftotext -layout`.
  - **NOR flash is excluded.** The page has four tables: SLC NAND, MirrorBit Eclipse,
    floating-gate NOR, and page-mode NOR. Only the first table is read: from its heading
    up to the MirrorBit heading. The NOR tables (S25FL, S25FS, S29GL...) are
    never parsed. Within the NAND table, only rows whose Spansion part number starts with
    `S34` are taken. All 19 rows are taken, and no `S34` part appears in the NOR tables.
  - Each row gives the Mouser stock number, Spansion part number, package, memory size
    (Gbit), access time, organization, supply voltage, max operating current, timing type
    and prices. Used: part number → `device_name`; package → `package`; memory size →
    `datasheet_capacity` and `total_size_b`; supply voltage range → `vcc_min_v` and
    `vcc_max_v`. Every part is SLC (from the table heading) and parallel. Not used: the
    Mouser stock number, current, timing type (`Asynchronous` for all) and prices.
  - Mouser lists both x8 and x16 organizations for most parts, so `bus_width` is left
    empty. Mouser's access-time column is left out for the same reason (unclear meaning).
- **Winbond:**
  - density, Vcc range, package and dimensions, bus width, page and spare size, and
    max SPI clock (single data rate);
  - two parts (`W25N01KVZEJR`, `W25N01KVZEJRG`) have no page size in the guide.
  - **W25N02MW, W25N04MW and W25N08MW parts were removed.** No datasheet could be
    found for these parts, though the purchasing guide lists them:
    - removed directly: `W25N02MWZEIG`, `W25N02MWTBIG`, `W25N04MWZEIG`, `W25N04MWZEIGG`,
      `W25N04MWTBIG`, `W25N08MWTBIG` and `W25N08MWZHIG`;
    - removed with them, as 13th-code "G" partners (see "Winbond 13th-code G" under
      Datasheets): `W25N02MWZEIGG`, `W25N02MWTBIGG`, `W25N04MWTBIGG`,
      `W25N08MWTBIGG` and `W25N08MWZHIGG`. Such a part shares its base number's datasheet, so with no
      datasheet for the base there is none for the partner;
    - this leaves Winbond with 422 parts, and no W25N02MW, W25N04MW or W25N08MW
      part remains;
    - the W25N02LW datasheet mentions `W25N02MWxxxG/T/R` in a register table, but
      that is a copy-paste slip in it, not a W25N02MW datasheet.
- **XTX:**
  - Two sheets: parallel NAND (11 parts, 10 kept) and SPI NAND (38 parts). The parallel sheet's
    headers are in English, the SPI sheet's in Chinese (产品型号 part number, 容量
    capacity, 电压 voltage, 温度范围 temperature range); both have the same columns.
  - Used: part number, capacity, Vcc range (`2.7 to 3.6V`, `1.7~1.9V`) and package.
    Temperature and status are left out. The `Data Sheet` column isn't recorded.
  - Two parallel parts are written in lowercase in the sheet (`XT27Q04ABSiga`,
    `XT27Q08ABSiga`). They are recorded in uppercase (`XT27Q04ABSIGA`), like the rest.
  - The sheet lists the PN27G parallel parts in a BGA24 6x8mm package. That is
    recorded as given.
  - **`PN27G02ABGG` was removed.** The parallel sheet lists it, but no datasheet was
    found for that number. The only related datasheet, PN27G02A
    (`f100cc61b2074090b8d4c68b8dc8abbd.pdf`), describes its numbers as `PN27G02ABGITG`.
    `PN27G02ABGG` lacks the temperature and packing letters, so it is probably a mistake
    in the sheet. It is left out of the database for now, so XTX has 48 parts.
- **Toshiba and Kioxia** (`Toshiba Kioxia/`):
  - **How they were found:** by searching Google for datasheets of the TC58NV series,
    and on alldatasheet.com. Every file in the folder is an alldatasheet.com copy (the
    PDFs say `Provided By ALLDATASHEET.COM`).
  - **Not all files are datasheets.** Some are product listings that came up under a
    part number's name:
    - `TC58NVG2S0FTA00*.PDF` is a Toshiba web page, `Product list of NAND Flash Memory SLC Middle Capacity`, saved as PDF in August 2012 (34 parts).
      - **Removed parts:** `TC58DVG02D5BAI6`, `TC58DVG02D5TAI0`, `TC58DYG02D5BAI4`,
        `TC58DYG02D5BAI6` (1 Gbit each), `TC58NYM9S3EBAI4` and `TC58NYM9S3EBAI6` (512 Mbit
        each), and `TC58NYG1S3EBAI4` (2 Gbit). No datasheet could be found for any of them. Apart from this page, they appear only in
        Kioxia's `NAND Flash Memory SLC Middle Capacity` web listing
        (`datasheets/Kioxia__NAND_Flash_Memory_SLC_Middle_Capacity__Web__cc2d41.pdf`),
        which is not a datasheet. They are left out of the database for now.
    - `THGAF4G8N2LBAIR*.PDF` is the Toshiba `Semiconductor Catalog Mar. 2016, Flash Memory` (67 raw NAND parts read). The file is named after THGAF4G8N2LBAIR, a part
      number that doesn't appear in the catalog text. The catalog's `NAND Flash Memories with an Integrated Controller` (e-MMC, UFS) section isn't read: that's managed
      NAND, not raw NAND.
      - **Removed parts.** No datasheet could be found for 18 parts from this catalog,
        so they are left out of the database for now. Each also appears in one or more
        listings, none of them a datasheet:
        - **A:** the 2016 `SLC NAND & BENAND` brochure (`TC58NVG0S3HTA00*.PDF`);
        - **B:** Kioxia's `Embedded Flash Memory` listing
          (`datasheets/Kioxia__Embedded-Flash-Memory__ea5b93.pdf`);
        - **C:** Kioxia's memory product list
          (`datasheets/Kioxia__Memory_Prod_List__74f5df.pdf`);
        - **D:** Kioxia's `NAND Flash Memory SLC Large Capacity` web listing
          (`datasheets/Kioxia__NAND_Flash_Memory_SLC_Large_Capacity__Web__823095.pdf`).

        | Part | Package, density | Also listed in |
        |---|---|---|
        | `TH58TEG6H2HBA4C` | 132-ball BGA, 64 Gbit | B |
        | `TH58TEG6H2HBAMC` | 132-ball BGA, 64 Gbit | B |
        | `TH58TEG7H2HBA8C` | 132-ball BGA, 128 Gbit | B |
        | `TH58TEG7H2HBASC` | 132-ball BGA, 128 Gbit | B |
        | `TH58TEG8H2HBA89` | 132-ball BGA, 256 Gbit | B |
        | `TH58TEG8H2HBAS9` | 132-ball BGA, 256 Gbit | B |
        | `TC58CYG1S3HRAIF` | 8-pin WSON, 2 Gbit (serial) | none (only another copy of this catalog). A Google search for it found only the datasheet of `TC58CYG1S3HRAIJ` (`datasheets/TC58CYG1S3HRAIJ.PDF`), which names only HRAIJ. |
        | `TC58NVG3S0FBAID` | 63-ball BGA, 8 Gbit | D |
        | `TC58NVG5H2HTA00` | 48-pin TSOP, 32 Gbit | A, B |
        | `TC58NVG5H2HTAI0` | 48-pin TSOP, 32 Gbit | A, B, C |
        | `TC58DVM92A5BAJ3` | 63-ball BGA, 512 Mbit | none (only another copy of this catalog, `datasheets/Kioxia__TH_Datasheet__45cc4d.pdf`) |
        | `TH58NVG3S0HBAI6` | 67-ball BGA, 8 Gbit | A, B |
        | `TH58NVG4S0FBAID` | 63-ball BGA, 16 Gbit | A, D |
        | `TH58NVG4S0FTAK0` | 48-pin TSOP, 16 Gbit | A, C, D |
        | `TH58NVG6H2HTA20` | 48-pin TSOP, 64 Gbit | B |
        | `TH58NVG6H2HTAK0` | 48-pin TSOP, 64 Gbit | A, B, C |
        | `TH58NVG7H2HTA20` | 48-pin TSOP, 128 Gbit | A, B |
        | `TH58NVG7H2HTAK0` | 48-pin TSOP, 128 Gbit | B, C |

        **Restored:** `TC58CYG0S3HQAIE` (16-pin SOP, 1 Gbit, serial) was removed for having
        no datasheet. It was put back when the TC58CYG0S3HxAIx family datasheet
        (`datasheets/Toshiba Memory America Inc_10242017_TC58CYG0S3HxAIx.pdf`, 2016-11-08)
        turned up: it names `TC58CYG0S3HQAIE (SOP16)`. Whenever a new datasheet arrives,
        the removed parts are checked against it.
    - `TC58NVG0S3HTA00.PDF` (and copies -1, -3, -4) is a 2-page Toshiba brochure, `SLC NAND & BENAND` (August 2016), with SLC NAND and BENAND product lists (66 parts).
      Only `TC58NVG0S3HTA00-2.PDF` is that part's datasheet.
      - **Removed parts.** No datasheet could be found for 7 parts from this brochure,
        so they are left out of the database for now. Apart from the brochure, they
        appear only in listings, none of them a datasheet: Kioxia's `Embedded Flash Memory` listing (B) and memory product list (C) (see the catalog's removed parts
        above), and an earlier edition of this brochure, `FAB_BENAND_1405`
        (`datasheets/Kioxia__SLC_NAND_BENAND__864fda.pdf`) (E). The brochure gives no
        density, so none is recorded.

        | Part | Package | Also listed in |
        |---|---|---|
        | `TH58NVG2S3HBAI4` | 63-ball BGA 9x11 | B, E |
        | `TH58NVG2S3HTA00` | 48-pin TSOP 12x20 | B, E |
        | `TH58NVG2S3HTAI0` | 48-pin TSOP 12x20 | B, C, E |
        | `TH58BVG2S3HTA00` | 48-pin TSOP 12x20 | B, E |
        | `TH58BVG2S3HTAI0` | 48-pin TSOP 12x20 | B, C, E |
        | `TH58BYG2S3HBAI4` | 63-ball BGA 9x11 | B, C, E |
        | `TH58BYG2S3HBAI6` | 67-ball BGA 6.5x8 | B |
  - **Duplicate files:** several files are byte-identical copies (`…-1.PDF` to `…-4.PDF`).
    Each distinct document is read once.
  - **Datasheets** (14 documents, 15 parts): TC58NVG0S3AFT05, TC58NVG0S3ETA00,
    TC58NVG0S3HBAI4, TC58NVG0S3HBAI6, TC58NVG0S3HTA00, TC58NVG0S3HTAI0,
    TC58NVG1S3BFT00 (also covers the x16 TC58NVG1S8BFT00), TC58NVG1S3ETA00,
    TC58NVG2S3ETA00, TC58NYG1S3EBAI5, TH58BVG3S0HBAI4, TH58BVG3S0HBAI6, TH58BVG3S0HTAI0,
    TH58BYG3S0HBAI4.
    - Read: bus width and density (title), page + spare, pages per block and block
      count (from the organization sentence; checked against the density and the valid-blocks
      maximum), Vcc range (DC operating conditions), `t_rc_ns` and `t_wc_ns` (min),
      `t_r_us` (max), `t_prog_us` and `t_bers_ms` (typical), and package.
    - For BENAND parts (TH58B…), `t_prog_us` and `t_r_us` are the single-page values
      (340 µs typical; 220 µs max).
    - `id_bytes`: the leading bytes of the ID code table that have one stated value.
      Older datasheets refer to a table for the later bytes, or give two alternatives (they vary with
      options), so only maker and device code are recorded for those (e.g. `98 D1`).
      For the x16 TC58NVG1S8BFT00, no ID is recorded (the table doesn't separate x8/x16).
    - `cell_type` SLC from ID byte 3 (bits I/O4–I/O3 = 00, a 2-level cell) where that
      byte is stated; otherwise from a listing that calls the part SLC.
    - `datasheet_rev` is the date printed in the datasheet's page footers, with its
      revision letter (e.g. `2019-10-01C`).
  - **Parts added from a datasheet found online** (1 part). `TC58DVM92A3TA00` is in no
    listing in this folder. Its datasheet was found online through a Google search
    and saved as `datasheets/TC58DVM92A3TA00.pdf` (Toshiba, `TENTATIVE`, 2008-12-10),
    and the part was added from it.
    - It is read by `toshiba_from_datasheets()` in `build_database.py`, because its
      layout differs from the datasheets above: an older small-page device with
      528-byte pages, two ID bytes and no ID code table.
    - Read, each stated exactly once: density (512 Mbit, from the title), page size
      and spare (528 bytes per page, of which 16 are a redundancy area, so 512 + 16),
      pages per block and block count (528 bytes × 32 pages × 4096 blocks, from the
      organization sentence), Vcc range, package, ID (maker and device code `98 76`), and the same
      timings as above.
    - Checks: the total bits stated in the description (553,648,128, with spare) and
      the valid-blocks maximum.
    - `cell_type` stays empty: the datasheet doesn't state it, and there is no ID byte 3
      to read it from.
  - **Toshiba or Kioxia** (best effort): a part is **Kioxia** when it is covered by a
    Kioxia-branded datasheet (Kioxia copyright notice). These are the four
    TC58NVG0S3H… datasheets of 2019: TC58NVG0S3HBAI4, TC58NVG0S3HBAI6, TC58NVG0S3HTA00
    and TC58NVG0S3HTAI0. Every other part is **Toshiba**: all the other documents carry
    Toshiba branding. The 2018 BENAND datasheets carry the Toshiba Memory Corporation name, the
    company's name before it became Kioxia, and count as Toshiba. Each part is recorded
    once, under one of the two names.
  - **BENAND is included.** BENAND is SLC NAND with built-in ECC, and the documents
    state it keeps the same NAND interface, command set and packages as raw SLC NAND.
    Unlike eMMC or OneNAND it is not behind a controller interface.
  - **Serial Interface NAND** (TC58C…, from the catalog) is recorded as `SPI`. The
    catalog gives a serial cycle time but no clock, so `spi_max_clock_mhz` is empty.
  - **Toggle-interface parts** (TH58TEG…, from the catalog) are recorded as
    `parallel`, with Vcc and VccQ ranges.
  - **How the listings were read:**
    - The three listings print shared table cells (density, page size, voltage,
      package) once for a group of rows.
    - **Catalog:** read from the words' positions on the page (`pdftotext -bbox`). Each
      column's cells are matched to the rows they are centred on, and every column has
      to cover every row exactly once.
    - **Product list:** each group of rows starts with its temperature cell and has
      exactly one page/block cell. Its density labels sit inside the group they cover,
      or after a group to cover it and the next. Every group must get exactly one. Its
      Vcc and package cells are not read: they are split over several lines and can't
      be tied to rows reliably.
    - **Brochure:** the density column is not read. Its cells are not centred on their
      rows: "2Gb" is centred on 5 of its 6 rows, and two 16Gb rows have no label at all,
      so which rows a density belongs to can't be told. Everything on the part's own
      row (page + spare size, package) is read. Its Vcc is nominal and not recorded.
    - **As a result, 23 parts that appear only in the brochure have no density**
      (e.g. TC58BYG0S3HBAI4, TH58NYG3S0HBAI6).
  - **Merging:** a part listed in several documents gets, for each column, the value
    from the first of: datasheet, catalog (2016), brochure (2016), product list (2012).
    Where the documents overlap they agree, except on one value: the four Kioxia
    TC58NVG0S3H… parts have a typical block erase time of 2.5 ms in their 2019 datasheets
    but 3.5 ms in the 2012 product list. The datasheet value is used.
- **Samsung** (`Samsung/`):
  - **How they were found:** a Google search for "Samsung NAND pdf". It led to these
    three files (as recorded in `Samsung/sources.txt`):

    | File | Downloaded from | What it is |
    |---|---|---|
    | `uqyp38toqsd0y0lgr232q3iohad9qz56.pdf` | https://lightcom.su/upload/iblock/599/uqyp38toqsd0y0lgr232q3iohad9qz56.pdf | Samsung datasheet (128M x 8 / 256M x 8) for K9F1G08R0A, K9F1G08U0A and K9K2G08U1A, last revision 1.0 (Jan. 27, 2006). The PDF is a ChipFind.net copy. |
    | `k9f1g08u0d.pdf` | https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/imx-processors/39739/1/k9f1g08u0d.pdf | Samsung datasheet (K9F1G08U0D, 1 Gb SLC)", Rev. 1.1, Nov. 2010. The PDF is a DataSheet4U copy. |
    | `ourdev_600104JXGI2K.pdf` | https://d1.amobbs.com/bbs_upload782111/files_35/ourdev_600104JXGI2K.pdf | **Not a Samsung document:** a third party's `NAND Flash Support List`, Revision V2.07, updated 2007-10-26. It lists NAND parts of several makers; see **NAND Flash Support List** below for how it is used. |

  - **Datasheet parts** (7): the orderable part numbers in each datasheet's product
    list, including the package suffix: `K9F1G08U0D-S` (TSOP1) and `K9F1G08U0D-B`
    (63-ball FBGA); `K9F1G08R0A-J`, `K9F1G08U0A-P`, `K9F1G08U0A-F`, `K9F1G08U0A-J` and
    `K9K2G08U1A-I` (52-ULGA).
    - Read: Vcc range (recommended operating conditions), page 2048+64 bytes, 64 pages
      per block, `block_count` (maximum valid blocks), `t_rc_ns` and `t_wc_ns` (min),
      `t_r_us` (max), `t_prog_us` and `t_bers_ms` (typical), and package.
    - The 2006 datasheet gives separate columns for its 1.8 V part (K9F1G08R0A) and its
      3.3 V parts. Each part gets its own column: tRC 50 / 30 ns, tWC 45 / 30 ns.
    - K9K2G08U1A is a two-die part (2 Gb, 2048 valid blocks).
    - `id_bytes`: K9F1G08U0D: `EC F1 00 95 40` (all five bytes). In the 2006 datasheet
      the 3rd ID byte is marked as not significant, so only maker and device code are recorded
      (`EC A1` for K9F1G08R0A, `EC F1` for K9F1G08U0A). For K9K2G08U1A the datasheet says
      the ID is the same as that of each K9F1G08U0A die in it, so `EC F1` is recorded.
    - `cell_type` SLC for K9F1G08U0D (stated in the datasheet title). The 2006
      datasheet doesn't state the cell type, so it's empty for its parts.
  - The other 30 Samsung parts come from the support list (see **NAND Flash Support
    List** below). Those are base part numbers without a package suffix, so a chip can
    appear twice: `K9F1G08U0A` (support list) and `K9F1G08U0A-P` (datasheet). Where
    they describe the same chip they agree (page size, Vcc range, device code).
  - **Parts added from datasheets on alldatasheet.com** (28 parts). Four more Samsung
    datasheets were found on alldatasheet.com through a Google search and saved in
    `datasheets/`. The parts in their product lists that weren't in the database were
    added from them. These datasheets are the only source for those parts. The files
    themselves carry no alldatasheet.com mark, so their source is as reported by the
    user.

    | File | Datasheet (last revision) | Parts added |
    |---|---|---|
    | `K9F1208U0A.pdf` | K9F12XXX0A, 512 Mb (64M x 8 / 32M x 16), Rev 1.2, Oct. 14th 2003 | 14: `K9F1208Q0A-D/-H` (TBGA), `K9F1208D0A-Y/-P`, `K9F1216D0A-Y/-P` (x16), `K9F1208U0A-Y/-P` (TSOP1), `K9F1208U0A-V/-F` (WSOP1), `K9F1216U0A-Y/-P` (x16) |
    | `K9F1208Q0B.PDF` | K9F1208X0B, 512 Mb, Rev 0.0, Apr. 24th 2004 (`Advance`) | 12: `K9F1208Q0B-D/-H`, `K9F1208D0B-Y/-P`, `K9F1208D0B-D/-H`, `K9F1208U0B-Y/-P`, `K9F1208U0B-D/-H` (FBGA), `K9F1208U0B-V/-F` |
    | `K9F1208U0M-.PDF` | K9F1208U0M-YCB0, K9F1208U0M-YIB0, 64M x 8, Rev 0.9, Apr. 20th 2002 | 2: `K9F1208U0M-YCB0`, `K9F1208U0M-YIB0` (TSOP1; no product list, the parts are in the title) |
    | `K9F1G08Q0A.PDF` | K9F1G08Q0A, K9F1G08U0A, 1 Gb, Rev 0.3, May 19, 2004 | 2: `K9F1G08U0A-Y` (TSOP1), `K9F1G08U0A-V` (WSOP1) |

    - **One row per package letter:** `K9F1208U0A-Y,P` in a product list gives
      `K9F1208U0A-Y` and `K9F1208U0A-P`, matching the existing Samsung rows (e.g.
      `K9F1G08U0A-P`).
    - **Package:** from the product list's PKG Type and the datasheet's package list:
      TSOP1 = 48-pin TSOP I 12x20mm, WSOP1 = 48-pin WSOP I 12x17x0.7mm, TBGA = 63-ball
      TBGA 8.5x15mm (A die), FBGA = 63-ball FBGA 8.5x13mm (B die).
    - **Per voltage:** the datasheets give one column per supply voltage, in the order
      of the recommended-operating-conditions table: 1.8 V (Q), 2.65 V (D), 3.3 V (U).
      Each part takes the Vcc range, `t_wc_ns`, `t_rc_ns` and `t_r_us` of its letter.
    - **Common to each datasheet:** page + spare (512 + 16 for the 512 Mb parts;
      2048 + 64 for K9F1G08U0A), pages per block, block count (the valid-blocks
      maximum), `t_prog_us` and `t_bers_ms` (typical).
    - **`id_bytes`:** maker and device code (e.g. `EC 76`, `EC 36`, `EC F1`). For the
      x16 parts (`K9F1216…`) the table gives the device code as `XX56h`, a 16-bit word
      with an unspecified upper byte, so no ID is recorded.
    - **`cell_type`:** stays empty; these datasheets don't state it.
    - **Not added:**
      - `K9F1G08Q0A`, which its product list says is only available in an MCP (not sold
        on its own).
      - `K9F1216Q0A`, which is mentioned only in the revision history.
    - **Already in the database:** `K9F1G08U0A-P` and `-F` come from the 2006 datasheet
      (see above), which is read first, so those rows keep the 2006 values. The two
      datasheets differ on page program time: 200 µs typical in 2006 (Rev 1.0) and
      300 µs in 2004 (Rev 0.3). So `K9F1G08U0A-Y`/`-V` (2004 sheet) have 300 µs and
      `-P`/`-F` have 200 µs.
    - **Read by** `samsung_from_datasheets()` in `build_database.py`; each value must
      be stated exactly once. In `device_to_datasheet.csv` these parts show
      "source datasheet (the part was added from it)".
  - **Parts added from multi-device datasheets** (30 parts). Seven more Samsung
    datasheets were found through a Google search and saved in `datasheets/`. Each was
    looked up for one device, named in its file name, but covers several:
    - stacked versions: two dies (…U1…), four dies (…U5…, TSOP1-DSP);
    - x16 and 1.8 V variants.

    **Most of the models below were found in the datasheet of another device, not
    looked up themselves.** Every orderable number in each product list was added.

    | File (looked up for) | Datasheet | Devices also found in it | Parts added |
    |---|---|---|---|
    | `K9XXG08UXA.PDF` (K9F4G08U0A / K9K8G08U1A) | Rev 0.1, Jan. 10. 2006 (Preliminary) | – (both named in the title) | `K9F4G08U0A-P`, `K9F4G08U0A-I`, `K9K8G08U1A-I` |
    | `K9K8G08U1M.PDF` (K9K8G08U1M) | Rev 0.0, Nov. 15. 2004 (Advance) | K9F4G08U0M | `K9F4G08U0M-Y/-P/-I`, `K9K8G08U1M-I` |
    | `K9LAG08U0M.pdf` (K9LAG08U0M) | Rev 0.7, June 24th 2006 (Advance) | K9HBG08U1M, **K9MCG08U5M** | `K9LAG08U0M-P`, `K9HBG08U1M-P/-I`, `K9MCG08U5M-P` |
    | `K9T1G08U0M.pdf` (K9T1G08U0M) | Rev 0.5, Oct. 25th 2004 (Preliminary) | – | `K9T1G08U0M-Y/-P/-V/-F` |
    | `K9W8G08U1M.pdf` (K9W8G08U1M) | Rev 0.5, May 31. 2004 | K9K4G08U0M, **K9K4G08Q0M**, **K9K4G16Q0M**, **K9K4G16U0M** | `K9W8G08U1M-Y`, `K9K4G08U0M-Y`, `K9K4G08Q0M-Y`, `K9K4G16Q0M-Y`, `K9K4G16U0M-Y` |
    | `K9WAG08U1A.pdf` (K9WAG08U1A) | Rev 1.1, July 18th 2006 | K9K8G08U0A, **K9NBG08U5A** | `K9K8G08U0A-Y`, `K9WAG08U1A-Y/-I`, `K9NBG08U5A-P` |
    | `K9WAG08U1M.pdf` (K9WAG08U1M) | Rev 1.0, Nov. 4th 2005 | K9K8G08U0M, **K9NBG08U5M** | `K9K8G08U0M-Y/-P`, `K9WAG08U1M-Y/-P/-I`, `K9NBG08U5M-P` |

    Devices in **bold** were in no other source. The rest were already in the database
    as base numbers from the NAND Flash Support List, and the datasheets add their
    orderable numbers.
    - **Product lists:** one row per package letter ("-Y,P" gives -Y and -P). In
      `K9W8G08U1M.pdf` the 3.3 V x8 row is written as the pattern `K9XXG08UXM-Y`. It is
      read as `K9K4G08U0M-Y` and `K9W8G08U1M-Y`, the two 3.3 V x8 devices the
      datasheet names; the package list names them `K9K4GXXU0M-YCB0/YIB0` and
      `K9W8G08U1M-YCB0/YIB0`.
    - **Packages:**
      - TSOP1 = 48-pin TSOP I 12x20mm;
      - WSOP1 = 48-pin WSOP I 12x17x0.7mm;
      - 52ULGA / 52TLGA = 52-pin ULGA / TLGA 12x17mm;
      - TSOP1-DSP = two TSOP I packages stacked (`48-pin TSOP I DSP 12x20mm`).
    - **Two-column timing tables** (K9LAG08U0M, K9WAG08U1A, K9WAG08U1M): the column
      headers stack several device names, so the text extraction can't tell which
      column is which. The rendered pages show that the first column is the
      four-die TSOP1-DSP device (K9MCG08U5M / K9NBG08U5x) and the second is the
      others. `t_wc_ns`, `t_rc_ns` and `t_r_us` are taken from the part's column. In
      `K9W8G08U1M.pdf` the columns are 1.8 V (Q) and 3.3 V (U), as with the
      supply-voltage table.
    - **Block count and density:**
      - `block_count` is the valid-blocks maximum for the device; stacked devices
        have their own row, e.g. K9WAG08U1A 16,384.
      - `total_size_b` and `datasheet_capacity` are calculated from it (blocks ×
        pages × page size). For single-die devices this was checked against the
        density stated in the description (4 Gbit for K9F4G08U0A).
    - **`id_bytes`:** from the ID table, which lists only the single-die device. All
      bytes given are recorded (e.g. `EC DC 10 95 54`).
      - In `K9W8G08U1M.pdf` the table gives the 2nd and 4th cycles but not the 3rd,
        so only maker and device code are recorded (e.g. `EC DC`).
      - Stacked devices aren't in the ID table, so their ID stays empty.
      - x16 parts (K9K4G16…) have no ID recorded, as for the other x16 parts.
    - **`cell_type`:** MLC for the K9LAG08U0M family (2 bits per memory cell, as its
      features state); empty for the others, whose datasheets don't state it.
    - **`t_prog_us` and `t_bers_ms`:** typical values. K9LAG08U0M gives tPROG in ms
      (0.8 ms = 800 µs).
    - **Read by** `samsung_multi_device_datasheets()` in `build_database.py`; each
      value must be stated exactly once.
  - **Parts added from a second batch of multi-device datasheets** (50 parts). Fourteen
    more Samsung datasheets were found through a Google search and saved in
    `datasheets/`. The same rules apply as above. **Again, many of the models were found
    in the datasheet of another device, not looked up themselves.**

    | File (looked up for) | Datasheet | Devices also found in it | Parts added |
    |---|---|---|---|
    | `K9F1G08U0B.PDF` (K9F1G08U0B) | Rev 1.0, Sep. 27. 2006 (Final) | – | `K9F1G08U0B-P` |
    | `K9F2G08UXA.PDF` (K9F2G08R0A / K9F2G08U0A) | Rev 1.3, June 4th 2007 | – (both named in the title; **K9F2G08R0A** was in no other source) | `K9F2G08R0A-J`, `K9F2G08U0A-P/-I` |
    | `K9K4G08U1M.PDF` (K9K4G08U1M) | Rev 0.8, Feb. 14. 2005 (Preliminary) | K9F2G08U0M, **K9F2G16U0M** | `K9F2G08U0M-Y/-P`, `K9F2G16U0M-Y/-P`, `K9K4G08U1M-I` |
    | `K9F2G08Q0M.PDF` (K9F2G08Q0M) | Rev 0.6, May. 19. 2004 (Preliminary) | **K9F2G16Q0M** (K9F2G08Q0M itself was in no other source either) | `K9F2G08Q0M-Y/-P`, `K9F2G16Q0M-Y/-P` |
    | `K9F5608X0D.PDF` (K9F5608X0D family) | Rev 1.1, Dec. 30th 2005 | – (all named in the title; **K9F5608R0D** and **K9F5608D0D** were in no other source) | `K9F5608R0D-J`, `K9F5608D0D-P/-J`, `K9F5608U0D-P/-J/-F` |
    | `K9L8G08U1A.PDF` (K9L8G08U1A); the same datasheet was also uploaded as `K9G4G08U0A.pdf` | Rev 0.1, Sep. 25 2006 (Preliminary) | K9G4G08U0A; **K9L8G08U1A** itself was in no other source | `K9G4G08U0A-P/-I`, `K9L8G08U1A-I` |
    | `K9HAG08U1M.pdf` (K9HAG08U1M) | Rev 0.5, Aug. 22. 2005 (Preliminary) | K9L8G08U0M, **K9MBG08U5M** | `K9L8G08U0M-Y/-P`, `K9HAG08U1M-Y/-P`, `K9MBG08U5M-Y/-P` |
    | `K9K1208U0C.pdf` (K9K1208U0C) | Rev 0.2, Jan. 17th 2001 (Final) | **K9K1208U0A**: the file is named K9K1208U0C but is the K9K1208U0A-YCB0/YIB0 datasheet, an earlier version of the device | `K9K1208U0A-YCB0`, `K9K1208U0A-YIB0` |
    | `K9K1G08U0B.pdf` (K9K1G08U0B) | Rev 0.1, Oct. 11th 2004 (Advance) | **K9K1G08R0B**, **K9K1G08B0B** | `K9K1G08R0B-G/-J`, `K9K1G08B0B-G/-J`, `K9K1G08U0B-G/-J` |
    | `K9K1208Q0C.PDF` (K9K1208U0C, the last Samsung part without a datasheet) | Rev 3.0, Oct. 25th 2004 | **K9K1208Q0C**, **K9K1208D0C**, **K9K1216Q0C**, **K9K1216D0C**, **K9K1216U0C** (x8/x16 at 1.8 / 2.65 / 3.3 V) | `K9K12{08,16}{Q,D,U}0C-G/-J` (12 parts, 63-ball FBGA 9x11mm) |
    | `K9K2G08U0A.pdf` (K9K2G08U0A) | Rev 1.0, Feb. 1 2006 | **K9K2G08R0A** (listed as `K9K2G08X0A-J`, 1.65–1.95 V) | `K9K2G08U0A-F`, `K9K2G08R0A-J` |

    Devices in **bold** were in no other source.
    - **No parts added from two of the files:**
      - `K9WAG08U1M.PDF` (Rev 0.2, May 2005) is an earlier edition of
        `K9WAG08U1M.pdf` (Rev 1.0, used above), and adds no parts.
      - `K9K2G08U1A.pdf` (Rev 0.7, May 2005) is an earlier edition of the
        K9F1G08/K9K2G08U1A datasheet in `Samsung/`, and all its parts are already
        in the database.
    - **Not added:** `K9F1G08R0A` (listed as MCP-only) and `K9G4G08B0A` (listed as
      MCP, to be determined), which aren't sold on their own.
    - **Overlap:** `K9F2G08Q0M.PDF` (May 2004) and `K9K4G08U1M.PDF` (Feb. 2005) both
      list the 3.3 V K9F2G08U0M / K9F2G16U0M. Those parts are taken from the newer
      file, and only the 1.8 V parts from the older one.
    - **Timing columns:** in the multi-column tables, the columns are 1.8 V / 2.7 V /
      3.3 V (`K9F2G08UXA`, `K9K2G08U0A`, `K9F2G08Q0M`, `K9K1G08U0B`), or per device as
      read from the rendered pages:
      - `K9K4G08U1M.PDF`: x16 K9F2G16U0M (tWC 45 / tRC 50) and x8 K9F2G08U0M
        (30 / 30). The stacked K9K4G08U1M isn't in that table, so its `t_wc_ns`,
        `t_rc_ns` and `t_r_us` stay empty.
      - `K9HAG08U1M.pdf`: the four-die K9MBG08U5M, then K9L8G08U0M and K9HAG08U1M.
      - `K9K1208Q0C.PDF`: column 1 holds all x8 parts and the 2.65 V / 3.3 V x16
        parts; column 2 holds only the 1.8 V x16 K9K1216Q0C (tWC / tRC 60 ns).
    - **`K9K4G08U1M-I`:** the datasheet gives no valid-block figure of its own (its one
      figure, 2,048, is for the single-die K9F2G… devices), so `block_count` stays
      empty. The density, 4 Gb, comes from the stated organization (512M x 8 bit).
    - **`id_bytes`:** all cycles where the ID table gives them (e.g. `EC F1 00 95 40`);
      only maker and device code where the table gives just the 2nd and 4th cycles
      (`K9F2G08Q0M`, `K9K4G08U1M`, `K9K2G08U0A`). There is no ID for x16 or stacked
      parts.
    - **`cell_type`:** MLC for the K9G4G08 / K9L8G08 / K9HAG / K9MBG parts (2 bits per
      memory cell); empty for the others.
    - **Package without dimensions:** K9K1G08…B's FBGA dimensions aren't in the
      datasheet text, so its package is recorded as 63-ball FBGA.
    - **Read by** `samsung_more_datasheets()` in `build_database.py`.
- **Hynix:**
  - **Main source:** the third-party NAND Flash Support List (see below); there is no
    Hynix listing. More Hynix datasheets were found while searching online for parts
    from that list, and saved in `datasheets/`. Three of them turned out to be for a
    different device from the one searched for, and one adds a second device to a part
    already listed.

    | Searched for | Datasheet found | Result |
    |---|---|---|
    | `HY27UU088G5M` | `HY27UG088G5M.PDF`: the HY27UG088G(5/D)M series datasheet (8 Gbit, x8), Rev 0.6, Dec. 2006 | Its two devices, `HY27UG088G5M` (48-pin TSOP1) and `HY27UG088GDM` (52-ULGA), were already in the database from the support list. Their rows now come from this datasheet. `HY27UU088G5M` itself was removed (no datasheet). |
    | `HY27UU08AG5M` | `HY27UH08AG5M.PDF`: the HY27UH08AG(5/D)M series datasheet (16 Gbit, x8), Rev 0.6, Dec. 2006 | Its two devices, `HY27UH08AG5M` (48-pin TSOP1) and `HY27UH08AGDM` (52-TLGA 12 x 17 x 1.0 mm), were already in the database from the support list. Their rows now come from this datasheet. `HY27UU08AG5M` itself was removed (no datasheet). |
    | `HY27UH088G2M` | `HY27UH088G2M.pdf`: the HY27UH088G(2/D)M series datasheet (8 Gbit, x8), Rev 0.5, Oct. 2005 (Preliminary), a DataSheet4U copy | `HY27UH088G2M` (48-pin TSOP1, already in the database) now comes from this datasheet, and `HY27UH088GDM` (52-TLGA 12 x 17 x 1.0 mm) was added (in no other source). |
    | `HY27UW08BGFM` | `HY27UK08BGFM.PDF`: the HY27UK08BGFM series datasheet (32 Gbit, x8), Rev 0.0, Feb. 2007 (Preliminary) | `HY27UK08BGFM` was added (in no other source). `HY27UW08BGFM` itself was removed (no datasheet). |

  - **Datasheet rows win:** the datasheets are read before the support list, so for
    `HY27UG088G5M`, `HY27UG088GDM`, `HY27UH08AG5M` and `HY27UH08AGDM` the datasheet
    values replace the list's. They agree where both give a value: ID (`AD DC` /
    `AD D3`), 2K + 64 page, 64 pages per block, density, 2.7–3.6 V, SLC. This also
    applies to `HY27UH088G2M`.
  - **Read from the datasheets**, each value stated exactly once:
    - product list (part, x8, Vcc range, package);
    - organization (page + spare, pages per block), the valid-blocks maximum
      (→ `block_count`) and density (title);
    - full ID from the device-identifier table (e.g. `AD DC 80 95`);
    - `t_wc_ns`, `t_rc_ns` (min), `t_r_us` (max), `t_prog_us` and `t_bers_ms`
      (typical).
    - `cell_type` SLC comes from ID byte 3: bits IO3–IO2 = 00, a 2-level cell in the
      datasheet's 3rd-byte table.
  - **HY27UH088G(2/D)M** (`HY27UH088G2M.pdf`):
    - The product list gives both devices in one row (`HY27UH088G(2/D)M`, with both
      packages, 48TSOP1 and 52-TLGA). The package list names them: `HY27UH088G2M-T(P)` 48-pin TSOP1 and
      `HY27UH088GDM-MP` 52-TLGA.
    - The features list also names `HY27UH088GDH-MP` once, under the 52-TLGA package.
      That is a typo for `HY27UH088GDM-MP`, not another device.
    - The ID table marks the 3rd byte as not significant, so only maker and device code are
      recorded. For the same reason `cell_type` stays empty: the datasheet doesn't
      state it.
    - Device codes are as stated: `AD D3` for HY27UH088G2M and `AD DC` for HY27UH088GDM.
      DCh is the code other Hynix 4 Gb parts use, so the GDM entry may be a datasheet
      error, but it is recorded as given.
    - Values otherwise as above: 8,192 blocks (valid-blocks maximum and organization
      agree), 8 Gb, tWC / tRC 50 ns, tR 30 µs, tPROG 200 µs, tBERS 2 ms.
  - **HY27UK08BGFM:**
    - It is four chips stacked in a 48-pin TSOP DSP (12 x 20 x 2.3 mm), with four
      chip enables (the x8 device is listed with 4 CE#), so `ce_count` = 4.
    - Its features page gives (2K + 64) bytes × 64 pages × 16,384 blocks, which would be
      16 Gbit. The title (32 Gbit, 4G x 8bit) and the valid-blocks maximum (32,768)
      agree with each other, so 32,768 blocks and 32 Gb are recorded.
    - The support list's `HY27UW08BGFM` is a 32 Gb **MLC** part, while HY27UK08BGFM is
      SLC by its ID, so the two aren't the same device.
  - **Removed** (no datasheet found; only in the support list): `HY27UU088G5M`,
    `HY27UU08AG5M`, `HY27UH084G2M`, `HY27UT084G2M` and `HY27UW08BGFM`.
  - **Read by** `hynix_from_datasheets()` in `build_database.py`.
- **NAND Flash Support List** (`Samsung/ourdev_600104JXGI2K.pdf`):
  - **What it is:** a third party's compatibility list, `NAND Flash Support List`,
    Revision V2.07, updated 2007-10-26. It is 3 pages long, and its notes are in
    Chinese. It names no company, so whose list it is (presumably a controller or
    device maker listing the NAND chips its product supports) is not known. **It is not
    a document by any of the NAND makers**: its values are that third party's, not the
    manufacturers'.
  - **Where it came from:** the Google search for "Samsung NAND pdf" (see Samsung). It
    is hosted on amobbs.com, a forum's file upload area:
    https://d1.amobbs.com/bbs_upload782111/files_35/ourdev_600104JXGI2K.pdf
  - **What it lists:** 90 rows in four tables: SLC small block, SLC large block, MLC
    large block, and `Others`. Each row gives manufacturer, part number, density,
    organization, SLC/MLC, block type, block size, page size, maker code, device code,
    operating voltage, application status and comments.
  - **What is used:** the rows of named NAND makers, under their vendor names in this
    database:

    | Manufacturer in the list | Vendor in the database | Rows | Added |
    |---|---|---|---|
    | SAMSUNG | Samsung | 30 | 30 |
    | HYNIX | Hynix | 25 | 15 (five replaced by datasheet rows, five removed; see **Hynix**) |
    | ST | STMicroelectronics | 9 | 7 under ST (one more, `NAND08GW3C2A`, is under Numonyx: its datasheet is Numonyx's) |
    | TOSHIBA | Toshiba | 8 | 1 (six removed, see below) |
    | Micron | Micron | 5 | 5 |

  - **Toshiba, not Kioxia:** the list's Toshiba parts are recorded under Toshiba, as
    the list names them (2007, before Kioxia existed).
  - **Not used:**
    - The `Others` table: 10 rows with no manufacturer named, and 3 StarRam rows. Most
      of these rows have a comment saying their ID is the same as a Micron or Hynix part
      (e.g. that a part's ID is the same as `MT29F4G08AAA`'s).
    - The `Organization` (e.g. `128MBx2` for two-chip parts), `Application Status`
      (`D/A`) and `Comments` columns. The colour coding the notes describe (grey = EOL,
      red = two chips, blue = four chips) is lost in the text and isn't used either.
  - **Read from each row:** density, cell type (SLC/MLC), page + spare size, block size
    (→ pages per block), maker and device code (→ `id_bytes`, two bytes, e.g. `EC DA`),
    and Vcc range. The list has no bus-width or package column, so those stay empty.
    Process notes in a part number are dropped (`K9G4G08U0A (65nm)` → `K9G4G08U0A`).
  - **The list is read last.** A part already in the database from its maker's own
    documents keeps that row, and the list's row is skipped. This applies to two parts,
    and the list agrees with the datasheet for both (same ID code, page size and Vcc):
    - `NAND512W3A` (ST datasheet);
    - `TC58NVG0S3AFT05` (Toshiba datasheet).
  - **`TH58NVG4D4C` was removed.** The list gives it as a Toshiba 16 Gb MLC part (2K + 64
    page, 256K + 8K block, ID `98 DC`, 2.7–3.6 V). The part itself couldn't be found
    anywhere else, so there is no datasheet for it either. The number is short for a
    Toshiba part number, which suggests it may be abbreviated or a mistake in the list.
    It is left out of the database for now.
  - **`TC58NVG2D4B` was removed** for the same reason. The list gives it as a Toshiba 4 Gb
    MLC part (2K + 64 page, 256K + 8K block, ID `98 DC`, 2.7–3.6 V). Like `TH58NVG4D4C`,
    the number looks misspelt or shortened, and the part couldn't be found elsewhere.
  - **`TC58NVG3D4C` was removed** for the same reason. The list gives it as a Toshiba 8 Gb
    MLC part (2K + 64 page, 256K + 8K block, ID `98 D3`, 2.7–3.6 V).
  - **`TH58NVG3D4BTG00` was removed.** The list gives it as a Toshiba 8 Gb MLC part (2K + 64
    page, 256K + 8K block, ID `98 D3`, 2.7–3.6 V). No datasheet could be found for it, so
    it is left out of the database for now.
  - **`TC58NVG1D4BTG00` was removed** for the same reason. The list gives it as a Toshiba
    2 Gb MLC part (2K + 64 page, 256K + 8K block, ID `98 DA`, 2.7–3.6 V).
  - **`TC58NVG0S3BFT00` was removed** for the same reason. The list gives it as a Toshiba
    1 Gb SLC part (2K + 64 page, 128K + 4K block, ID `98 F1`, 2.7–3.6 V).
- **Fidelix** (`Fidelix/`):
  - **How it was found:** a Google search for "Kingston SLC NAND pdf". It led to a
    Fidelix datasheet hosted on TI's E2E support forum (as recorded in
    `Fidelix/sources.txt`):
    https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/791/FMND2GxxU3J_5F00_Rev00.pdf
    The datasheet doesn't mention Kingston; it is a Fidelix document.
  - **Source:** the datasheet `SLC NAND FLASH (FMND2GxxU3J), 2Gbit (256M x 8bit / 128M x 16bit) NAND Flash Memory`, Rev. 0.0, Dec. 2017, marked `Confidential`
    (a PowerPoint-made PDF).
  - **Parts:** the 6 part numbers in `models.txt`: FMND2G08U3J-IA/-ID/-IF (x8) and
    FMND2G16U3J-IA/-ID/-IF (x16).
    - `models.txt` was copied from the datasheet's Table 1 (product list) with one field
      per line (part number, organization, operating range, package), separated by
      blank or space-only lines. It is read four fields at a time.
    - Every part is checked against Table 1, and they all match.
  - **Read from the datasheet:**
    - bus width, Vcc 2.7–3.6 V and package (Table 1);
    - cell type SLC (stated in the features) and ONFI 1.0 (feature
      summary);
    - page 2K+128 bytes for x8 and 1K+64 words for x16, both recorded as 2048+128 bytes;
      128K-byte blocks → 64 pages per block;
    - planes: 1024 blocks per plane, 2048 per device → `planes_per_lun` 2;
    - `block_count` 2048 (maximum valid blocks, Table 14);
    - `id_bytes` from Table 9, all five bytes: `AD DA 90 95 46` (x8), `AD CA 90 D5 46`
      (x16);
    - `t_r_us` 30 (max), `t_rc_ns` and `t_wc_ns` 25 (min), `t_prog_us` 300 and
      `t_bers_ms` 3.5 (typical), from Table 18 and the AC characteristics.
  - **Packages:** 48-pin TSOP 12x20mm (the datasheet states the TSOP size). The 63- and
    67-ball FBGA dimensions are only in the package drawings, which don't extract as
    text, so they are recorded without dimensions.
  - The block size line also gives two block sizes, 128K+8K and 128K+4K bytes. The page-size
    table gives 128 spare bytes per page for both bus widths, so 128 is recorded.
  - The datasheet's maker code is ADh, which is the code also used by Hynix parts.
    It is recorded as the datasheet gives it.
  - **Parts added from a second Fidelix datasheet** (4 parts).
    - **How it was found:** it was uploaded as `datasheets/Fidelix FMND1G08S3D.pdf`
      while checking whether some Dosilicon chips are originally Fidelix ones (Dosilicon
      took over Fidelix's NAND line).
    - **The datasheet:** FMND1GXXX3D (3 V / 1.8 V, x8 / x16, 1 Gbit), Rev.09
      (Sep. 8. 2016), Fidelix-branded.
    - **Its product list:** six devices. `FMND1G08S3D` and `FMND1G08U3D` are already in
      the dosilicon.com list (Dosilicon's own 2020 FMND1GXXX3D datasheet lists only those
      two). The other four were added under **Fidelix**, as the datasheet is branded:
      `FMND1G08L3D`, `FMND1G16L3D` (2.5–3.0 V), `FMND1G16S3D` (1.7–1.95 V) and
      `FMND1G16U3D` (2.7–3.6 V). All four were found in a datasheet looked up for another
      device.
    - **Values:** from the product list (base number, organization, Vcc range,
      package as listed: "FBGA" or `FBGA, TSOP`); density from the title; SLC from the
      part-numbering legend (classification digit 3 = SLC, large block).
    - **Read by** `fidelix_from_datasheets()` in `build_database.py`.
    - **`Fidelix FMND2G08S3D-ID.pdf`, uploaded at the same time,** is despite its name
      a Dosilicon-branded FMND2GXXX3D datasheet (Rev.06, Jul 10, 2020). Its six parts
      already have a datasheet, so it adds nothing.

## Filling empty columns from datasheets (`filled_from_datasheets.csv`)

Started at the user's request, once every part in the database had a datasheet. The build
runs `lib/fill_from_datasheets.py` after the datasheet matching. It reads each part's
datasheet (the one in `device_to_datasheet.csv`) and fills empty cells.

- **Datasheet over source.** Where the part's vendor source gave a different value, the
  datasheet's value replaces it (principle 3; at first, source values were kept).
- **Only the vendor's value can be replaced.** A value filled by one datasheet rule is
  never changed by another in the same build.
- **What "different" means:** numbers are compared as numbers, so "3.60" equals "3.6".
- **ID bytes:** a two-byte ID from a support list counts as replaced when the datasheet
  gives the full run ("AD F1" → "AD F1 80 1D").
- **First run with the rule:** 35 values replaced, each listed with the replaced value
  in `filled_from_datasheets.csv`:
  - XTX Vcc 1.9 → 1.95 V (15 parts);
  - 8 ID bytes extended (Hynix, ST);
  - 7 SPI clocks (ISSI 104 → 133 MHz, MX35LF2GE4AD 133 → 104 MHz);
  - `K9NBG08U5M-P` tRC 50 → 25 ns;
  - W25N02LVCEJG / …G spare 64 → 128 bytes (page size 2,176 = 2048 + 128 bytes), and
    their size with spare recalculated.

- **One value or none.** A column is filled only when the datasheet states exactly one
  distinct value for it. A datasheet whose devices differ (e.g. two page sizes, or 1.8 V
  and 3.3 V parts together) is skipped for that column, to be handled per device later.
- **Tested against what's already known.** Each pattern was first run on the parts that
  already had the value from another source. It was kept only if it reproduced all of
  them: 0 disagreements in 96 page/spare sizes, 154 pages-per-block values and 182 cell
  types.
  - **Vcc** first failed this test: multi-voltage datasheets gave 56 disagreements. It was
    then read per device (below), and now reproduces 645 known values. The only exceptions
    are the 15 XTX parts noted under Vcc.
- **Several densities in one datasheet.** 24 datasheets that cover several densities were
  checked by hand, and each states the filled value for all of its devices (in one
  page-size or block-size line for all of them).
- **Record.** Every filled or replaced cell is listed in `filled_from_datasheets.csv`.
  - **Columns:** vendor, part, column, value, the replaced source value if any,
    datasheet, revision (where known), page, and `rule`, the place on the page in our
    own words.
  - **No quotes (principle 8):** the words the value was read from are kept locally, in
    `TODO/local/filled_quotes.csv`.
  - **Page:** found by locating the quoted words in the datasheet's text, page by page.
    Of the first 8,262 rows, 7,780 have a page and 455 are calculated. The other 27
    were read from two places at once (a name and a row elsewhere), so no single page
    applies.
  - **Rewritten** on every build.
- **Columns so far:**
  - `cell_type`: an explicit statement that the device is SLC (or MLC …), in the
    title and features (first pages).
  - `page_size_b`, `oob_size_b`: a statement giving the page as main + spare bytes: the
    page-size line (for x8 where the datasheet gives both widths), or Samsung's
    page-program or data-register line.
    - Byte figures only. An x16 part gets the x8 byte figure, the database's convention for
      x16 pages (1K+32 words = 2048+64 bytes).
    - `oob_size_b` is added to an existing `page_size_b` only when the page sizes agree.
  - `pages_per_block`: a block-size statement in pages.
  - `vcc_min_v`, `vcc_max_v`:
    - **What counts:** every supply-like range in the datasheet, in its various written
      forms (with a tilde, a dash or "to"; with or without a V after each end). The low end
      is 1.6–3.0 V, the high end 1.85–3.7 V, and the width 0.2–1.0 V. Ranges inside
      test-condition wording are ignored.
    - **One range:** if the datasheet states one range, and its first pages don't name
      both a 1.8 V and a 3 V device, that range is used.
    - **Several ranges:** otherwise, the range written after the part's own name is used,
      as in a product-list row (part, width, supply range). The name is the part's
      longest prefix in the text, at least 8 characters. The range must come within 70
      characters, with no other part number, page header, table heading or
      test-condition wording in between. Every such statement must agree.
    - **Independent check:** for vendors whose part numbers carry a voltage code (Winbond
      V/W, ESMT F59L/F59D, Samsung U/Q/R, Micron A/B, XTX G/Q, Dosilicon U/S and Q/M,
      GigaDevice U/R, ISSI ML/MW, Numonyx W/R, FORESEE S/U), all 163 filled ranges match
      the code. The codes are only used for this check, never to fill a value.
    - **XTX:** for 15 XTX 1.8 V parts, the xtxtech.com list gives 1.7–1.9 V, while their
      datasheets state 1.7–1.95 V. The source value was kept at first. Under the
      datasheet-wins rule, it is now 1.95 V.
    - **ESMT datasheet error:** the F59D8G81XA (2Y) datasheet gives VCC 1.7–1.95 V in its
      features, but 2.7–3.6 V in its AC test condition, apparently copied
      from the 3.3 V datasheet. The features value is used.
    - **Names:** a match of the part's name must be the part itself or a prefix of it,
      never a sibling. Before this fix, `HY27UH088GDM` was read from the row of
      `HY27UH088G2M`. It cost 13 Vcc fills that came from sibling rows (now 208).
  - `block_count`:
    - **Rule:** density ÷ (page size × pages per block), filled only when the datasheet
      states that number as a count of blocks (e.g. in the device-size line). Counts per
      plane, die, LUN or CE don't count.
    - **Why:** without this, counts per plane and per die were taken.
    - **Tested:** the rule reproduces all 176 known counts that it can check.
  - `id_bytes`: only from two clear forms.
    - **ID-table row:** a run of space-separated hex bytes starting with the vendor's
      JEDEC maker code (EC Samsung, 2C Micron, EF Winbond, C8 GigaDevice/ESMT/ISSI, 20
      ST/Numonyx …) right after the part's own name in an ID-table row.
    - **SPI JEDEC instruction row:** the Read JEDEC ID (9Fh) output in the instruction table, in a datasheet for
      one density.
    - **Written as:** all the bytes the row gives.
    - **Excluded:** comma-separated runs. They are parameter-page fields: a Micron run starting
      with 2Ch is a capacitance value, not an ID.
    - **Tested:** 22 of 22 known values reproduced.
    - **Extended (second pass):**
      - **Every name form:** an ID row may use the base name (`W29N04GV`) while the
        ordering table names the full part (`W29N04GVBIAA`). Every
        prefix of the part's number is tried, at least 8 characters, never a sibling's.
        ISSI's `IS34/35ML01G084(X8)` counts as a name of both IS34ML01G084 and
        IS35ML01G084, and a trailing "(X8)" is ignored.
      - **Nested runs:** when the datasheet's runs only extend one another (an ESMT table
        with five bytes, another adding a sixth), the shared run is taken.
      - **Tables keyed by density, width and voltage** (Cypress/SkyHigh, Dosilicon): read
        from the layout text, in the 30 lines after
        a Read ID / ID Definition heading.
        - **Matching:** a row is used when its density (on the row, or the table's only
          density), width and voltage fit the part, and every attribute the table
          distinguishes is stated.
        - **Strict cases:** a row stating a width or voltage never matches a part whose
          width or voltage differs or is unknown. A 2.5–3.6 V ("L") part matches neither
          a 1.8 V nor a 3 V row.
        - **Single row:** a table with one row (ESMT's maker / device code table,
          Winbond SPI's manufacturer and device ID figure) is used only in a datasheet for one
          density and one voltage.
        - **Excluded:** x16 rows written as 16-bit words (`00E5h`) are not read, so those
          x16 parts stay in stage 2.
      - **Tested:** 28 of 28 checkable known values reproduced.
      - **Reviewed:** every new fill was read against its row.
        - Two errors were caught this way and fixed before the build: x16 parts given an x8
          row, and an "L" part given the 3 V row.
        - The same ID on parts of different densities is expected for multi-die packages
          (Read ID returns the first die's ID), as Micron's tables list per device.
      - **Result:** `id_bytes` filled for 328 parts (was 103). 627 are still empty, and
        the stage-2 ID rows went from 292 to 67.
  - **Timings:** only labelled feature lines that say which value they are, matching the
    database's conventions.
    - **Forms:** `t_r_us` a page-read / random-read time marked as maximum; `t_prog_us` a
      page-program time marked as typical; `t_bers_ms` a block-erase time marked as typical
      (µs converted); `t_rc_ns` a serial-access / read-cycle time marked as minimum.
    - **Skipped** for datasheets that state more than one supply range, name both a 1.8 V
      and a 3 V device, or cover several densities. Their feature list gives one device's
      figures, while the AC tables have a column per device.
    - **Tested:** 0 disagreements with known values (tR 16, tPROG 10, tBERS 16, tRC 48).
    - **Not read yet:** `t_wc_ns`.
  - **ONFI parameter page.** Many datasheets print the ONFI parameter page as a table of
    byte offsets and values. The offsets are fixed by the ONFI standard, so a row's
    offset says what its value means. Values are little-endian.
    - **What counts:** a row is read when it has the offsets, a description with the
      expected words (e.g. data bytes per page for 80–83) and no device name, then
      exactly the field's number of hex bytes. Rows given per voltage, and rows the
      datasheet marks as reserved, are skipped.
    - **Fields:**
      - 4–5 revision → `onfi_version`, the highest ONFI revision bit set (e.g. 02h = 1.0,
        0Eh = 2.1). A revision of 00h (SPI NAND pages) leaves it empty.
      - 80–83 / 84–85 → `page_size_b` / `oob_size_b`.
      - 92–95 → `pages_per_block`.
      - 102 bits per cell → `cell_type` (1 = SLC, 2 = MLC, 3 = TLC, 4 = QLC).
      - 100 → `luns_per_ce`; 113 interleaved address bits *n* → `planes_per_lun` = 2^n.
      - 129–130 timing mode support → `onfi_timing_mode`, recorded as the **highest
        supported mode** (1Fh = modes 0–4 → `4`).
    - **Per-device fields:** LUNs, planes and timing mode can differ between the devices
      of one datasheet. They are filled only from a datasheet for one density; otherwise
      they go to stage 2.
    - **tR maximum (137–138):** never filled. Some datasheets give a different maximum in
      the feature list, e.g. ESMT: 30 µs maximum in the features against 80 µs on the parameter
      page, with or without internal ECC. It goes to stage 2.
    - **Plausibility:** if any value a datasheet's parameter page gives is implausible
      (page outside 512–32,768 bytes, spare outside 8–4,096, and so on), none of that
      page is used. A GigaDevice table that extracts its bytes out of order showed this
      is needed.
    - **Tested:**
      - Known values: 1,099 reproduced, none differing (page and spare sizes, pages per
        block, cell types, LUNs).
      - Geometry: for every single-density datasheet, blocks per LUN × LUNs × pages ×
        page size fits the part's density exactly, as 1 CE (298 parts) or 2 CEs (4). The
        exceptions are the N48R and B47T 3D TLC dies, whose geometry isn't a power of two.
      - The 2-LUN results are known two-die packages (S34ML08G1/G2, W29N08GZ, W25N04/08,
        MX60…8G).
    - **First run:** 2,187 cells newly filled, including `onfi_version` 301,
      `luns_per_ce` 483, `planes_per_lun` 265 and `onfi_timing_mode` 88. The new page
      geometry also let 196 more block counts be checked and filled (572 in all).
  - **Timings in datasheets covering several voltages or densities** (second pass). Two
    rules on top of the single-value one:
    - **Labelled values.** A value is used when every feature statement for that timing
      in the datasheet carries a label, and exactly one value's label fits the part. Label
      forms:
      - a voltage in the qualifier (e.g. a typical program time for 3.3 V and another
        for 1.8 V), matched to the part's voltage class;
      - part names after the value (e.g. a random-access time followed by S34ML02G2,
        S34ML04G2);
      - a density before the value (a density label, or a note naming the density),
        matched to the part's density.
    - **Unlabelled values backed by the timing table.** A single unlabelled feature value
      is used for every device only if the datasheet's own timing table agrees. Every row
      of that symbol (tPROG, tBERS, tR, tRC) must hold the same numbers: the value alone,
      or, for typical values, the value and one larger maximum.
      - **Why:** Samsung tables have a column per device (e.g. tRC 50 and 30 ns, or tR 20
        and 20 µs against a feature-list 25 µs). Those fail, which is what this rule is for.
    - **Tested:** against values from other sources, labelled values had no
      disagreement. Table-backed values had one: `K9NBG08U5M-P`, where the support list
      gives tRC 50 ns but its datasheet (K9WAG08U1M) has one tRC column, 25 ns, for all
      devices. The source value was kept at first; under the datasheet-wins rule, it is
      now 25 ns.
    - **Result:** 24 labelled and 378 table-backed timings added.
  - `bus_width`: from the memory organization, tied to the part.
    - **Product-list row:** the ORGANIZATION column right after the part's name
      (part, width, supply range).
    - **Otherwise, for parallel parts:** the widths the datasheet's organization states
      (e.g. 128M x 8, or a bus line listing x8 and x16). Used only when there is exactly one.
    - **Convention:** parallel parts get `x8` / `x16`; quad-SPI parts get `x1/x2/x4`.
      A width that doesn't fit the part's interface is not used.
    - **Tested:** 191 known widths reproduced, none differing. A first pattern read
      Macronix's bus line listing x8 and x16 as x8 only. The list now counts both widths, so such a
      datasheet gives no single answer.
    - **Result:** 123 filled (90 parallel, 33 SPI). Now that widths are known, 7 more ID
      bytes came from width-specific rows of ID tables.
  - `package`: from the datasheet's product list (user's choice), read from the layout
    text by column position, because these tables use merged cells.
    - **The table:** a header with PART NUMBER and PACKAGE / PKG. For each row, the
      package cell is the text chunk reaching into the package column, package names
      only, kept as the datasheet writes it (e.g. `48TSOP1 / 52-ULGA`).
    - **Merged cell:** a table with one package cell for all its rows gives it to every
      part it names (Hynix centres one cell across four parts).
    - **Base parts:** a base number collects the cells of its suffixed rows,
      `K9F1G08U0A` from its -Y,P row (TSOP1) and -V,F row (WSOP1) → `TSOP1 / WSOP1`. Hynix's
      `HY27US0812(1/2)B` names both HY27US08121B and HY27US08122B.
    - **Missing cell:** if one of a part's rows has no cell of its own, nothing is filled.
    - **Result:** 30 of the 81 parts without a package (Hynix, Samsung, ST/Numonyx),
      each checked against its table.
  - `spi_max_clock_mhz`: the **highest clock the datasheet states** (user's choice).
    - **Sources:** an fC row in the AC table, a feature line giving the clock frequency
      (number before or after the words), or a statement of the highest supported clock.
    - **Not clocks:** equivalent or effective dual/quad rates (e.g. 208 MHz given as
      twice 104 MHz) and MT/s data rates.
    - **Several voltages:** for a datasheet covering several voltages, the highest clock
      may be another device's, so it goes to stage 2.
    - **Tested:** 202 known clocks reproduced. Two fixes were needed first:
      - Winbond's 208/266/332 MHz equivalent (dual/quad) rates were being taken as clocks;
      - ESMT's 83 MHz (number before the words, and an fC row with a dash in the
        row) were missed, leaving only the per-command 74 MHz.
    - **Source differences:** 4 parts where the website and the datasheet differ. ISSI
      IS37/38SML…8B: issi.com 104 MHz, datasheet fC 133 MHz. MX35LF2GE4AD:
      macronix.com 133 MHz, datasheet (MX35LF4GE4AD) 104 MHz. The datasheet wins (user's
      rule), so these are now 133 MHz and 104 MHz.
    - **Result:** 67 parts filled.
  - **Vcc from the datasheet's numbering chart.** For a datasheet covering several
    voltages, the part's own voltage code is decoded with that datasheet's chart.
    - **Where the code sits:** Micron, after level and classification (MT29F4G08AB**A**…);
      ST/Numonyx, after the density (NAND02G**W**3…); GigaDevice, GD9F**U**… and
      GD5F1GM7**U**E.
    - **Which charts count:** only charts that state the range together with the code
      (Micron, ST/Numonyx, and GigaDevice in both its table and its inline form). The
      lookup is confined to the numbering / ordering-scheme section.
    - **Nominal-only charts:** Etron, ISSI and Dosilicon charts give only a nominal
      voltage per code, which isn't a range (principle 6). Those parts
      stay in stage 2.
    - **VccQ:** a Micron code whose chart line gives both VCC and VCCQ ranges (code
      C: VCC 2.7–3.6 V, VCCQ 1.7–1.95 V) would also fill `vccq_*`. No part in the
      database has such a code yet.
    - **Tested:** 33 known ranges reproduced, none differing. 97 parts filled.
  - **tRC and tWC from the AC table** (parallel parts). The minimum is filled when every
    row of the symbol in the datasheet gives the same single number (only a minimum, e.g. tWC 25 ns).
    - **Rejected rows:** a row with several numbers, i.e. a column per device or per
      ONFI timing mode.
    - **Tested:** 164 known values reproduced. The only differences were source errors,
      now replaced (the datasheet wins):
      - F59D2G81XA tRC 45 → 30 ns (the datasheet gives 30 ns minimum for tRC and tWC);
      - IS34/35MW01G084/164 tRC 25 → 45 ns (AC table);
      - K9NBG08U5M-P tWC 45 → 25 ns.
    - **Result:** 204 tWC and 133 more tRC filled.
  - **More page geometry.** New wordings for pages per block:
    - blocks × pages in the array description, and the page count in the address map
      (Winbond SPI);
    - page × pages × blocks in one line (Dosilicon / Fidelix; this form also
      gives page and spare);
    - a block = pages equation written without spaces;
    - a sentence saying how many pages a block contains.

    Etron's product rows give page, spare and pages per block for each part named (part,
    density, voltage, ECC, page + spare, pages, blocks).
    - **Tested:** 645 known pages-per-block and 475 page/spare values reproduced. The
      one difference was a source error: TH58NVG4S0FTA20 spare 256 → 232 bytes (its
      organization: 4096 + 232 bytes × 64 pages × 8192 blocks).
    - **Result:** 230 pages per block, 71 page sizes, 74 spare sizes; the new geometry
      let 159 more block counts be checked and filled.
  - **CE count and LUNs from the numbering chart.**
    - **Micron:** a `Classification` table gives die, CE# and R/B# per code (e.g. code
      D: 2 dies, 1 CE#). The code follows the width, after the level letter in
      charts that have a Level field; older charts (M29B) have none.
    - **GigaDevice:** the NAND-type code of the chart, with its dies and CE#.
    - **Result:** `ce_count` = CE#, `luns_per_ce` = dies ÷ CE#. 126 known values
      reproduced, none differing; 89 CE counts and 47 LUN counts filled.
  - **Overnight pass (user away; uncertain cases left in stage 2).**
    - **Parameter pages with columns:** a row followed by more value bytes (e.g. two
      4-byte block counts in a row) may hold a column per device, so it is read only when every
      further column repeats the value (the same for all devices). A following
      comma-separated run is the next row's
      field and doesn't count. No earlier parameter-page fill was lost by this.
    - **Parameter pages in datasheets covering several densities:** a page may describe
      one density only (S34ML01G1 has 1 plane, 02G1 has 2). LUNs, planes and timing mode
      are taken for a part only if the page's own geometry (blocks per LUN × LUNs ×
      pages per block × page size), times the part's CE count (1 if not known), is
      exactly the part's density. A page of the 2 Gb device thus never "fits" a 4 Gb
      part twice over. 45 planes, 22 timing modes and 15 LUN counts were added.
    - **Pages per block, ranked:** block-size statements come first. Address-map counts
      are read only when nothing else is stated, because W25N01GV also shows an unrelated
      address map (with 256 pages).
    - **Page size:** written with a lowercase k (FORESEE).
    - **Cell type:**
      - Dosilicon / Fidelix charts define the classification digit after the voltage
        letter (1 and 3 = SLC, 2 and 4 = MLC, small / large block; DSND8G08U**3**N →
        SLC).
      - ISSI titles, which give SLC together with the ECC requirement.
      - Tested: 333 known cell types reproduced, none differing; 68 filled.
      - Not done: the 100 old Samsung parts. Their datasheets state no cell type in a
        form read here, so they stay empty.
    - **Bus width:**
      - the part's name with its width in parentheses (SkyHigh parameter-page rows);
      - a voltage then the width after the part's name (Hynix ID tables).

      177 known widths reproduced, none differing; 13 filled (SkyHigh S34ML…04 is x16, as
      its rows state).
    - **Result:** 320 cells added, none changed or emptied. Stage 2 is down to 1,086
      rows. Still waiting for a decision: the tR maximum from parameter pages (259), and
      the timings of mixed-voltage or mixed-density datasheets (329).
  - **Second overnight pass.**
    - **Vcc via the nominal voltage.** Two statements of the same datasheet are
      chained: its chart gives the nominal voltage of the part's code (Etron, Alliance,
      ISSI and Dosilicon charts), and the datasheet gives the range of that nominal (a
      nominal voltage followed by its range). The chain is used only
      when the chart gives one nominal for the code and the datasheet one range for it.
      32 known ranges reproduced, none differing; 43 Etron and Alliance parts filled.
      ISSI and Dosilicon don't state a range together with the nominal, so they stay in
      stage 2.
    - **Page size labelled by density:** page sizes stated per density, e.g. one for
      1 Gb / 2 Gb and one for 4 Gb (Macronix). The label must include the part's density.
    - **A comparison bug fixed.** Spare sizes are added only where the page size agrees
      with the source's. Some vendor readers give the page size as a number (2048),
      while the datasheet value was compared as text ("2048"), so the two never matched.
      With the fix, 42 Macronix spare sizes were filled.
    - **Error found in the pushed data, and removed.** Some parameter pages give a field
      per device, with a device label before each value:
      - spare bytes per page, labelled with a full part name (S34ML…G2);
      - spare bytes, labelled with a short code and the spare size (S34ML…G3);
      - spare bytes, labelled with the part name and spare size (S35ML…G3);
      - logical units, labelled with a Winbond part pattern (W29N08GV…).

      Such a row was read as if it held one value for all devices. That gave spare sizes
      to the S34ML…G2/G3, S34SL…G2 and S35ML…G3 parts from another device's label (e.g.
      S34ML01G2 got 128, though its label row is for the S34ML02G2), and LUN counts to
      the W29N08GV…AA parts from the …AD variant's row. Rows whose description carries
      such a label are now skipped. The 12 spare sizes (and their sizes with spare) and
      the 4 LUN counts they gave were emptied: these are cells this stage had filled, not
      source values.
      - **The SkyHigh parts:** their candidate page sizes (2048+64 / 2048+128) are in
        stage 2.
      - **Not done:** reading the labelled rows per part was tried and abandoned. In the
        flattened text the rows don't separate reliably, which gave nonsense such as
        "LUNs 34".
    - **Result of both passes:** 469 cells added since the last commit; 28 wrong cells
      emptied, none changed. Stage 2: 1,045 rows.
  - **Third pass, by vendor (easiest gaps first).** The empty cells were counted per
    vendor and column, ranked by how plainly the datasheets state them, and the easiest
    were done.
    - **SPI bus width (`x1/x2/x4`, the convention for quad SPI).** Filled when the
      datasheet states the modes:
      - x1, x2, x4 written out (Micron titles, FORESEE's I/O Type column);
      - Standard, Dual and Quad SPI described (XTX chapters, SkyHigh and Etron feature
        lines);
      - the chart's bus-width code: Etron (04 = x4), Alliance (04 = quad SPI).

      Agrees with all 213 known `x1/x2/x4` values; 91 filled. The 21 Micron SPI parts
      whose catalog says `x1` are now `x1/x2/x4`, as their datasheets state (the
      datasheet wins).
    - **Program and erase times from timing tables, under each vendor's symbol** (tPP /
      tPROG; tBE / tERS / tBERS). The typical value is read from rows with the Min column
      blank: a dash then typical and maximum, or just typical and maximum.
      - Every row of the symbol must agree. Variants such as tPROG_ECC and tLPROG are
        other symbols.
      - Used only for cells still empty. ESMT's F59D1G161LB/MB datasheets contradict
        themselves (feature list 300 µs, table 350 µs), and the feature value filled
        earlier stays.
      - Tested: 424 known program times and 443 erase times reproduced, none
        differing; 240 and 294 filled (Winbond SPI included).
      - Not done: read times (tRD / tR) from these tables. Most give separate values
        with ECC off and on (tRD1 / tRD2, tRD_ECC), which is the open question of which
        tR to record, so they are left.
    - **ID bytes from more table layouts:**
      - a row per byte (Byte 0 the maker code, Byte 1 the device ID with the density
        and voltage it applies to, and so on; Micron, Macronix, Toshiba). Bytes
        must follow in order with one value each. A row with a column per device, or
        another value in between, ends the run (a first version took the 4 Gb column
        for a 1 Gb Macronix part, caught in review). Every density, voltage or width
        written in a row must fit the part.
      - Etron / Alliance `ID Definition Table` (address, value, R), only in a datasheet
        for one device.
      - Winbond's identification table, which gives a 16-bit device ID per device name
        (e.g. DF22h for W35N02JW → `EF DF 22`),
        for the device named. 32 known Winbond IDs reproduced, none differing.
      - 139 ID bytes filled in all. The byte-row results had no known values to compare
        against, so each was read against its row.
    - **Result:** 764 cells filled since the last commit; 21 changed (Micron x1 →
      x1/x2/x4); none emptied.
    - **Still to do, harder:**
      - CE count, planes and LUNs for parts without a parameter page (pin lists or
        architecture drawings);
      - read times (the ECC question);
      - ONFI version and VccQ for parts that predate ONFI or have no separate VccQ,
        where they don't apply.
  - `total_size_with_oob_b`: calculated (principle 4) once density, page and spare sizes
    are all known.
- **"Why nanddb" (user's request, 6.12.2026).** `docs/why_nanddb.md`, also the
  website's "Why" page: what the database is for, who could use it, what it gives
  nfiop, and its license in short with examples (`LICENSE.md` remains what counts).
- **Kernel patches from the drafts (user's request, 6.12.2026).** The SPI drafts were
  turned into ten Linux patches, each entry checked against its datasheet; they are kept
  outside the repository (not sent). Checking them found errors in the drafts, which
  came from the database, so they are listed here to fix:
  - `W25N01KW`: 96 spare bytes (64 + 32 of ECC parity, "(2048+64 Byte) + 32 Byte"), not
    64.
  - Alliance `AS5F31G04SND`: 4-bit ECC (its datasheet gives 4-bit for the 2048+64 part,
    8-bit for the others), not 8; rev B `AS5F32G04SNDB`/`AS5F34G04SNDB`: 2048+64 pages
    and 4-bit ECC, not 2048+128.
  - Etron `EM73D044VCR`, `EM73E044VCG`: 4-bit ECC, not 8 (the datasheets cover an 8-bit
    and a 4-bit part each).
  - Dosilicon `DS35x2GA`, `DS35x2GB`: two planes (a plane-select bit in the column
    address), although their parameter pages say 00h for the interleaved address bits.
  - XTX `XT26G0xC`: the minimum valid blocks ("Minimum number of valid blocks (NVB) 1004
    Total available blocks per die 1024") and the ECC ("8 bit ECC option, per 512
    bytes") are stated in forms the readers don't read yet.
  The drafts generator also put the two GigaDevice IDs under "no driver": maker code
  C8h is shared by `gigadevice.c` and `esmt.c`, and it now takes the driver named after
  the part's vendor.
- **The consistency warnings checked (user's request, 6.12.2026).**
  `check_consistency.py` warned for 44 parts whose ONFI timing mode allows a shorter read
  cycle than their `t_rc_ns`. Each was checked in its datasheet:
  - **ESMT `F59D4G81XB(2X)`, `F59D8G81XA(2Y)` (2): the database was wrong.** Their
    `t_rc_ns` of 45 ns came from ESMT's website list; both datasheets state 30 ns (AC
    table, and "tRC/tWC: 30ns" in the features), which fits their timing mode 3. Two
    reader gaps had kept the datasheet value out, and are fixed:
    - **Split AC symbol:** the AC row extracts with the symbol split around its label
      ("t Read Cycle Time RC 30 - ns"), which the table reader now reads.
    - **Features line not replacing:** the features-line reader ("tRC/tWC: 30ns") only
      filled empty cells; as the datasheet wins over a vendor list, it now replaces
      them.
  - **The other 42: the datasheets contradict themselves.** In each, the parameter page
    (bytes 129-130) claims a timing mode that the datasheet's own AC table does not
    meet. The AC table's minimum tRC is what the part is specified to; the parameter
    page's claim appears carried over from a faster sibling. The database keeps both
    values as stated, so the warning stays.
    - **Winbond `W29N02GW/Z`, `W29N02KW/Z`, `W29N04GW/Z`, `W29N04KZ`, `W29N08GW/Z`
      (1.8 V, 37 parts):** modes 0-4 claimed (`1Fh`, tRC ≥ 25 ns); the 1.8 V AC table
      gives tRC 35 ns (mode 2).
    - **ESMT `F59L2G81XA(2B)`, `F59L4G81XB(2X)`, `F59L8G81XA(2Y)` (3.3 V, 3 parts):**
      modes 0-5 claimed (`3Fh`, 20 ns); the AC table and features give 25 ns (mode 4).
    - **Micron `MT29F8G08ABBCAH4-IT:C` (1.8 V):** the parameter-page row labelled with the
      1.8 V part number claims modes 0-4 (`1Fh`); the AC table and features give 30 ns at
      1.8 V (mode 3).
- **ID lookup on the website (user's request, 5.12.2026).** The parts page has an
  "Identify a chip by its ID bytes" panel: it lists every part whose ID matches the bytes
  typed (in full, or as far as the shorter goes), with the part's status in the Linux
  reports, and names the maker code's vendors. For a parallel chip it also says what the
  classic device code means (the rule of `utils/check_ids.py`); it says nothing about the
  device code when every match is an SPI part. Nothing typed leaves the browser.
- **The Linux reports kept current (user's request, 5.12.2026).** The SPI report's
  generator moved into the repository (`utils/linux_spinand_report.py`, from scripts kept
  outside it), so all three Linux documents are generated by `utils/`. The workflow
  `.github/workflows/linux-reports.yml` fetches `drivers/mtd/nand/` of Linux mainline
  every Monday, rebuilds the database, reruns the three generators, and opens a pull
  request when a report changed in more than its date and kernel commit. The generators
  also write each part's status (`docs/linux_spi_status.csv`,
  `docs/linux_parallel_status.csv`), which the website's ID lookup shows.
- **Reliability columns: valid blocks, endurance, partial programs (user's request,
  5.12.2026).** Three new columns (`database_structure.md`, "Reliability").
  - **`min_valid_blocks`:** a valid-block statement whose maximum is the part's block
    count ("Valid Block Number NVB 1004 - 1024 Blocks", ST's table per density); the
    minimum must be 90 % or more of the blocks. Where the text has none: the parameter
    page's bad blocks maximum per LUN (bytes 103-104), as blocks less that times the
    part's LUNs.
  - **`pe_cycles`:** "100,000 Program / Erase cycles", "100K P/E cycles", or the parameter
    page's block endurance (bytes 105-106: a value and a power of ten). Block 0's
    guarantee ("valid up to 1K program/erase cycles", bytes 107-109) is skipped.
  - **`nop`:** "Number of Partial Program Cycles in the Same Page ... 4", "(NOP) ... must
    not exceed 4", or the parameter page's programs per page (byte 110).
  - **The text and the parameter page together:** they must agree; where a datasheet
    states two values they go to stage 2 (138 questions). Most are real double statements:
    Winbond's features give 100,000 cycles where the parameter page gives 60,000
    (`06h, 04h`); Hynix gives a NOP for the main and the spare array.
  - **Result:** filled `min_valid_blocks` for 609 parts, `pe_cycles` for 875, `nop` for
    924; no other value changed. `check_consistency.py` checks them (valid blocks 90-100 %
    of the blocks, 1000 to 10^7 cycles, NOP 1 to 16).
  - **The Linux drafts** now take the maximum bad blocks per LUN from the part's
    `min_valid_blocks` (blocks less valid blocks, per LUN) where it is known.
- **Parallel NAND without ONFI, against Linux's ID table (user's request, 5.12.2026).**
  `utils/linux_raw_nand_report.py` writes `docs/linux_parallel_nand_missing.md`, the
  parallel counterpart of the SPI report. A parallel chip without a parameter page is
  known to Linux only through `nand_flash_ids[]` (`drivers/mtd/nand/raw/nand_ids.c`): by
  full ID, or by the device code (legacy entries with a fixed geometry; extended entries
  with page, spare and block decoded from the 4th ID byte, as `nand_decode_ext_id()` and
  Toshiba's and AMD's adjustments do).
  - **Which parts:** parallel parts whose `onfi_version` is `n/a` (317). A part whose
    datasheet mentions ONFI but whose version wasn't read is left out: it most likely has
    a parameter page.
  - **Compared:** page, spare, erase block, chip size per chip enable and bus width, as
    Linux would take them from the part's ID bytes. Not compared: the spare of a Toshiba
    SLC part with fewer than six ID bytes (Linux's 24 nm rule reads the 6th), the page
    and block of Samsung and Hynix 6-byte MLC IDs (decoded their own way), and anything a
    shorter ID than four bytes doesn't give.
  - **Result (Linux 7.4-rc5):** 283 detected as described, 1 detected with another chip
    size (Hynix `HY27UH088GDM`), none missing, 33 without ID bytes.
- **Draft Linux entries for missing SPI parts (user's request, 5.12.2026).**
  `utils/linux_spinand_drafts.py` reads the `SPINAND_INFO()` tables of a Linux tree and
  writes `docs/linux_spi_nand_drafts.md`: a draft entry for each SPI NAND ID the database
  knows and Linux doesn't (70 IDs, 141 part numbers; Linux 7.4-rc5).
  - **From the database:** the ID bytes after the maker code, `NAND_MEMORG()` (blocks per
    LUN are the part's blocks over its LUNs; the physical spare, as Linux counts it) and
    `NAND_ECCREQ()`.
  - **Not from the database, marked in each draft:** the read-ID method (the driver's),
    the operation variants, flags and ECC info (copied from the most similar entry of the
    same driver), and the maximum bad blocks per LUN (copied only where that entry has
    the same number of blocks, else `TODO`).
  - **Not drafted:** an ID whose parts differ in the database (XTX `0B 15`).
  - The drafts are a starting point for a kernel patch: nothing is sent upstream.
- **Timings and internal layout (user's request, 5.12.2026).** More readers, and fixes
  found on the way.
  - **Fixes to how datasheets are read:**
    - **Vendor-folder datasheets:** 56 parts have their datasheet in a vendor folder
      (ST, Toshiba/Kioxia, Numonyx, Samsung, Fidelix, Cypress). `device_to_datasheet.csv`
      names them without `vendors/`, so the fill stage had read them as empty texts.
      They are now read.
    - **Symbol-font characters:** PDFs set in the Symbol font extract µ, +, =, minus,
      ×, the dash, ±, ≤ and ≥ as private-use characters; these are mapped back
      ("25 µs", "(2048 + 128)"). Wingdings bullets, which share the code points, are left
      alone.
    - **The ONFI `n/a` rule** searched for "ONFI" ignoring case, which matches
      "c-onfi-rm": a datasheet that says "confirm" counted as mentioning ONFI. It now
      looks for the word ONFI.
  - **Timings read now:**
    - a timing-table row with a label or a "STR/DTR" column between the symbol and the
      numbers ("tPP STR/DTR 250 700 us", "tWC Write Cycle Time 25 ns"), an em dash for a
      blank, and the `tBERASE` symbol;
    - read times with on-chip ECC off and on where the ECC-on row is given per supply
      voltage (Micron: "tR_ECC 45 70 µs" for 3.3 V, "55 80 µs" for 1.8 V), or where the
      table has a column per voltage under each of min, typ and max (Dosilicon). A plain
      tR row beside a tR_ECC symbol is the ECC-off time, whatever its split label says.
    - AC tables with a column per voltage ("1.8 Volt 2.7 Volt 3.0 Volt"; "3.3V 1.8V Min
      Max Min Max"): the part's voltage's column.
    - the "only value the datasheet gives" rule (4.12.2026) no longer takes a feature
      line's read time when the part's own row of a product table states another (ST's
      1 Gb 1.8 V parts: 15 µs in their row, "Random access: 12µs" in the features).
  - **Layout read now:**
    - a parameter-page field that every printed copy of the page gives with the same
      value holds for each of the datasheet's devices (Winbond W35N: byte 113, one plane);
    - where the copies differ only in the LUN count, the count whose geometry is the
      part's density (LUNs x chip enables x blocks x pages x page);
    - stated plane counts: per die ("2 planes/die", the extended parameter page's
      "Planes per lun"), and for the whole part ("Number of Planes: 1", "(2 planes, 1024
      blocks per plane)" checked against the block count, "2Gb : 2 plane per device")
      only for a part with one die;
    - stated LUN counts: the extended parameter page's "Luns per target", and "split
      into 2 die" over the part's chip enables.
  - **Caught before commit:**
    - **IDs:** an ID read only in part no longer replaces a longer one it begins (Kioxia
      `98 F1` against `98 F1 80 15 72`), and an ID table's byte given as alternatives
      ("00h or 80h") ends the ID. A table's classic device code isn't taken for a part of
      the other width (Toshiba's `DAh` is an x8 code; the datasheet also covers the x16
      `TC58NVG1S8BFT00`).
    - **Width:** a list of widths ("×16 ×8 ×8 ×16", a pin assignment's column heads) isn't
      a product-list row.
    - **Pages per block:** a stated value the part's density, page size and block count
      rule out isn't taken (Fidelix's datasheet also describes an 8K-page device with 256
      pages per block).
  - **Result:** filled 133 `t_r_us`, 49 `t_prog_us`, 79 `t_bers_ms`, 113 `t_wc_ns`, 12
    `t_rc_ns`, 35 `planes_per_lun`, 41 `luns_per_ce` and a few more. ONFI fields: 239
    `onfi_version` and 235 `onfi_timing_mode` set to `n/a`; 26 `n/a` (ONFI, VccQ) taken
    back where the newly read datasheets do mention them. Changed: SkyHigh `S34ML0xG3`
    `t_rc_ns` 25 → 20 (the datasheet's AC table; the vendor list's 25 was replaced). Still
    empty: `t_r_us` 200, `t_prog_us` 177, `t_bers_ms` 121, `t_wc_ns` 195, `planes_per_lun`
    473, `luns_per_ce` 224.
- **Package codes in part numbers (user's request, 5.12.2026).** The numbering
  tables (`part_numbers/`) now read the package code where the scheme's chart defines
  one: 65 codes in 16 schemes (Winbond, Samsung, Toshiba/Kioxia, Micron, Macronix
  `MX35`, XTX, SkyHigh/Spansion, Longsys, Etron, Alliance `AS5F`, ST/Numonyx). Each code
  is written as its chart describes the package; a code the chart gives two meanings
  is left out (Samsung `D`, ST `ZA`/`ZB`).
  - **Checked:** 557 parts carry a code the tables define. `decode_part.py --check`
    compares each with the part's package, by family, pins and body size where both
    state them: all agree. Two kinds of wording count as agreeing: land-grid arrays of
    different thickness classes (Samsung's decoder says ULGA where its datasheets say
    TLGA), and a size in mm against one in mil (Micron's "16-pin SO 10.3mm x 10.3mm",
    stored as "16-pin SOP (300 mils)").
  - **Filled:** only empty package cells, 10: three Micron `…WP` parts (48-pin TSOP I)
    and seven Toshiba parts (`TSOP` or `BGA`, as far as Toshiba's decoder names them).
    The other 39 parts without a package are base part numbers, with no package code.
  - **The package merge** (`ic_packages.csv`, still open) isn't settled by this: the
    charts mostly confirm what the sources already say, in their own wording.
- **ECC columns (user's request, 5.12.2026).** Three new columns (described in
  `database_structure.md`, "ECC"): `on_chip_ecc`, `ecc_bits`, `ecc_step_b`.
  - **What is read:** statements of an ECC strength, "N bit(s) per/for each S bytes" in
    its forms ("4bit/528Byte", "8-bit ECC per (512+28)B", "8bit ECC for each sector
    (512bytes + 32bytes)", "8 bit correction per 512 Bytes is necessary"), and the ONFI
    parameter page's byte 112 (bits of ECC correctability per 512 bytes; 00h and FFh
    give nothing). "On chip 8-Bit ECC" gives the strength without a step.
  - **Not read:** an ID byte's "ECC Level" key (it lists every level with its code),
    block-0 guarantees ("valid block up to 1K cycles with 1-bit ECC"), revision-history
    lines, statements for one temperature grade, and steps in words (x16 parts'
    "4bit/256Word").
  - **Which statement counts:** a stated requirement ("ECC Requirement", "minimum
    required ECC", "is required", the parameter page) before the ECC an endurance or
    retention figure assumes, before any other mention. Within that tier the datasheet
    must state one strength; several go to stage 2 (none did).
  - **The step** is in data bytes: a sector given with its spare ("528 bytes", "540
    bytes") counts the largest power of two within it, as 528 = 512 + 16 data + spare.
  - **`on_chip_ecc`:** `yes` where the datasheet describes an internal, on-chip, on-die,
    built-in or embedded ECC, "ECC logic on the chip", or an ECC enable bit (`ECC-E`,
    `ECC_EN`); a row of an ID-byte table ("Internal ECC: ECC Disabled") doesn't count.
    `no` only for a parallel part whose datasheet states an ECC requirement and never
    describes an on-chip ECC. An SPI part is never set to `no` by this rule.
  - **Result:** filled `ecc_bits` for 885 parts (840 with `ecc_step_b`) and
    `on_chip_ecc` for 898 (495 `yes`, 403 `no`); no other value changed.
  - **Checked against Linux:** 208 SPI parts match an entry of Linux's SPI NAND tables
    (`NAND_ECCREQ`, Linux 7.4-rc5). 197 agree. 11 differ, each on the datasheet's own
    statement, which wins (principle 1):
    - Alliance `AS5F34G04SND…` (4 parts): the C-die datasheet's parameter page gives
      08h, 8 bits; Linux has 4. These parts' IDs also differ from the Linux entry (see
      `linux_spi_nand_missing.md`).
    - XTX `XT26G04D-B` and its family (7 parts): the datasheets base their endurance on
      "14bit/520bytes ECC"; Linux has 8 bits per 512.
  - **Checks:** `check_consistency.py` checks the values (`ecc_bits` 1 to 72,
    `ecc_step_b` a power of two from 256 to 4096 given only with `ecc_bits`,
    `on_chip_ecc` yes or no). The website's table has an ECC column.
- **New files from the user (5.12.2026).**
  - **Kioxia's product list:** two pages of a Kioxia brochure ("SPECIFICATIONS, Product
    List", downloaded from Arrow.com), now a source (`Kioxia/kioxia-product-list.pdf`,
    `build_database.py`: `kioxia_product_list()`).
    - **Already known:** its SLC NAND and BENAND parts all are, from the
      Toshiba/Kioxia sources, or are among the parts removed for having no datasheet.
    - **New:** its SERIAL NAND table adds the 8 HRAIJ parts. The source reads density,
      page + spare and package from it.
    - **Left out:** e-MMC and UFS, which are managed storage, not raw NAND.
    - **With a datasheet (added):** `TC58CVG2S0HRAIJ` (the user's new datasheet) and
      `TC58CYG1S3HRAIJ` (`datasheets/TC58CYG1S3HRAIJ.PDF`, already in the collection).
      Their datasheets fill the rest, and their IDs (`98 ED 51`, `98 DB 40`).
    - **Without a datasheet (removed, like the catalog parts above):**
      `TC58CVG0S3HRAIJ`, `TC58CVG1S3HRAIJ`, `TC58CYG0S3HRAIJ`, `TC58CYG2S0HRAIJ`,
      `TH58CVG3S0HRAIJ`, `TH58CYG3S0HRAIJ`. The `…HRAIG` datasheets in the collection
      name only HRAIG.
  - **Winbond `W25N01GV` Rev R (2023):** the matcher now takes it, the newest revision,
    for the `W25N01GV` parts instead of Rev O. No value changed.
  - **Not added: `W35T51NW`.** It is an octal NOR flash: its datasheet never mentions
    NAND, and its commands are NOR's.
  - **Caught before commit:** removing an assumed SLC from the new Kioxia source also
    removed the Longsys source's SLC (the same line of code), which its datasheets do
    state ("Serial SLC NAND"). It was put back.
  - **Result:** 1,153 parts; no existing value changed.
- **Hynix and Toshiba/Kioxia part numbers decoded (5.12.2026).** The user provided the
  vendors' own decoders (`part_numbers/README.md` lists them):
  - **Hynix's `HY27` chart:** 2005, repeated in the 2007 change notice with codes `K`
    and `W`.
  - **Toshiba's *Part Number Decoder for Toshiba NAND Flash*:** revision 1.3, 2010,
    for 56 nm to 24 nm raw NAND.
  - **ISSI's *Flash Part Decoder*:** its SLC NAND section confirms the ISSI codes
    already in the table.
  - **What they give:**
    - Hynix: Vcc range (or a nominal voltage), cell type and dies, width, density, and
      CE count from the mode;
    - Toshiba: nominal Vcc, density, cell type, width with page and block size, and CE
      count from the mode.
  - **Not decoded:** Toshiba's BENAND (`TC58BVG…`) and serial (`TC58CVG…`) parts use
    interface letters the 2010 decoder doesn't define.
  - **Tested:** every decoded value agrees with the stored one:
    - Toshiba/Kioxia: page size 44, width 44, pages per block 39, cell type 39;
    - Hynix: width 19, cell type 20, CE count 15.
  - **Result:** no value changed:
    - 44 `ce_count` (Toshiba 37, Kioxia 4, Hynix 3);
    - 13 `luns_per_ce` (Hynix: dies / CEs);
    - 7 `cell_type`;
    - 5 `pages_per_block`;
    - 3 `bus_width`.
    Part numbers now decode for 964 of 1,151 parts.
- **OCR for PDFs without usable text (user's request, 5.12.2026).** With `tesseract` installed:
  - **The fallback:** the build reads a PDF whose text layer is missing (a scan) or
    garbled (font encodings that come out as symbols) by OCR instead: each page at
    300 dpi, in `text_cache/`, with a marker file. Values read from such text have
    `[OCR]` in their rule in `filled_from_datasheets.csv`.
  - **Opened this way:** the 5 PDFs of the stage-1 list "open the unreadable PDFs"
    (Cypress `S34MS01G2_2G2_4G2`, two Micron files, two copies of Winbond `W25N02KW`).
  - **Their results**, checked against the parts' other values:
    - `S34MS…`: Vcc 1.7–1.95 V, 64 pages per block, t_PROG 300 µs, t_RC 45 ns;
    - `W25N02KW`: 64 pages per block and 2048 blocks, which give its 2 Gb.
  - **`n/a` undone where the readable text says otherwise:** cells set to `n/a` because
    the garbled text "never mentioned" ONFI or VccQ are empty again where the OCR text
    does mention them (`S34MS…`, `W25N02KW`'s ONFI version).
  - **A new part from a scanned datasheet:** `TC58V64FT` (Toshiba, 64 Mbit, 1998), from
    the user, joins like `TC58DVM92A3TA00`, as a part known from its datasheet only.
    - **Only cross-checked values** are taken (`build_database.py`,
      `toshiba_scanned_datasheets()`):
      - each is read exactly once;
      - "528 bytes × 16 pages × 1024 blocks" must give the stated 69,206,016 bits;
      - the block size "(8K + 256) bytes" must give the spare;
      - the supply "3.3V ±0.3V" and VccQ "3.0 V to 5.5 V" both stand in the AC
        table's heading twice;
      - the ID `98 E6` stands in the ID read waveform with its labels.
    - **Left out:** values the OCR garbled (the features' supply line, the timing
      tables).
  - **Not used: OCR of ID tables in PDFs that have text.** Their IDs are drawn as
    tables with a column per bit. At 300 and 450 dpi, OCR read `C8h` as `2h` and broke
    the rows, so the IDs of XTX, Longsys, ESMT SPI and Micron SPI parts stay empty
    rather than risk wrong bytes.
  - **Result:**
    - 1 new part (1,151 parts);
    - 35 empty cells filled from OCR text (pages per block 14, block count 10, Vcc 6,
      t_PROG 4, t_RC 1), with 3 `x8/x16` widths following;
    - 26 `n/a` cells empty again;
    - no stored value otherwise changed.
- **More ID bytes from the text: other maker codes and two layouts (5.12.2026).** Many
  datasheets thought to lack an ID in their text did have one:
  - **Other maker codes.** Dosilicon's FMND parts use `F8h` (Fidelix's code); Eon's
    `C8h`; some older ESMT parts `92h`. The readers now try these too (the ID check
    accepts them).
  - **Samsung's Read ID figures** ("Device Code(2nd Cycle) 3rd Cycle … K9K8G08U0M D3h 51h
    95h 58h"):
    - **Which row:** the part's row, with the figure's maker code.
    - **"Same as":** a row "Same as K9K8G08U0M" takes that part's row.
    - **Skipped cycles:** where the header skips a cycle (3rd byte "don't care"), only
      the bytes up to it are taken.
  - **ISSI's tables with a column per width** ("Description X8 X16 … Device Code (3.3V)
    63h A3h Device Code (1.8V) 53h 93h"): the part's width and voltage. These ISSI parts
    get their width and voltage from the part-number step, so the reader also runs after
    it.
    - **The ID check skips ISSI's own codes:** ISSI's `9Dh` device codes follow its own
      definition (2nd byte = density, voltage, interface bits; `A3h` is x16 3.3 V 8 Gb).
      The ID check now checks only their maker code; the classic table had flagged 2
      parts.
  - **Tested:** the two new readers agree with all 42 stored Samsung IDs they overlap.
  - **Result:**
    - 50 ID cells filled: Dosilicon 27, Samsung 11, ISSI 8, Eon 3, ESMT 1.
    - 11 Samsung IDs from the support list had two bytes; the datasheet's are longer and
      replace them.
    - From the new IDs: 33 LUN counts, 36 plane counts and 4 cell types.
    - Parts without ID bytes: 218 → 168; parts with all core columns: 837 → 886 (77.0%).
- **Macronix SPI orderables with their own device IDs (user's decision, 5.12.2026).**
  Macronix's product pages list base part numbers (`MX35UF4G24AD`). Their datasheets'
  Read ID tables give the device ID per orderable number ("MX35UF4G24AD-Z4I … B5h",
  "MX35UF4G24AD-Z4I8 … F5h"), with the maker code `C2h` and byte 2 `03h` shared.
  - **Split** (principle 2): a base part whose orderables have different device IDs
    becomes one row per orderable. Each row:
    - copies the base row's values;
    - is linked to the same datasheet (`how_matched` names the base part);
    - gets its own ID, read from its labelled row.
  - **Not split:** a base part with a single orderable listed (`MX35LF1G24AD`,
    `MX35UF1G24AD`, only `-Z4I`) keeps its row and takes that orderable's ID.
  - **Result:**
    - `MX35LF2G24AD`, `MX35LF4G24AD`, `MX35UF2G24AD` and `MX35UF4G24AD` became `-Z4I` and
      `-Z4I8` rows (8 rows for 4; the database has 1,150 parts);
    - 10 IDs filled (`C2 14 03` … `C2 F5 03`);
    - no other value changed;
    - `vendors.csv` counts 45 Macronix parts.
- **Core data, step 2: the other core columns (5.12.2026).** Each rule below was
  checked against the values already stored before it filled any:
  - **Density from the title:** where neither the source nor the datasheet's body gave
    the density, the one density stated in the first 600 characters ("4 Gigabit (512M
    x 8)", "1 GBIT (128M × 8 BIT)") fills `total_size_b`, and its words
    `datasheet_capacity`. Agreed with all 183 stored densities.
  - **Pages per block from the block and page sizes:** "Page size: (2048+64) byte …
    Block size: (128K+4K) byte" gives 64 when data and spare give the same ratio.
    Statements labelled with densities ("1Gb/2Gb: … 4Gb: …") count for the part's
    density only. Agreed with all 26 stored values. The block count then follows
    (calculated).
  - **Cell type:**
    - The features are searched in the first 16,000 characters (XTX's "Single-level
      cell (SLC) technology" stands at 12,600), and "1bit/cell" counts. Agreed with
      all 457 stored cell types.
    - Where the datasheet defines the 3rd ID byte as "Internal chip number, Cell type",
      its cell-type bits are decoded like the dies.
  - **Only large-page IDs are decoded:** dies, planes and cell type now come from the
    3rd and 5th ID bytes only for large-page parts (page 2048 or more, or a 4th byte
    saying so). In small-page parts the 3rd byte is a fixed value: Hynix
    `HY27US081G1M`'s `A5h` decoded as 2 dies and MLC for a single-die 1 Gb SLC part.
    - **Correction:** the LUN count of 2 that `HY27US081G1M` got this way in an earlier
      commit is empty again.
  - **`x8/x16` for base part numbers sold in both widths:** where the datasheet's
    organization gives x8 and x16 (an open stage-2 question) and the part number matches
    a numbering scheme without its width code (SkyHigh `S34ML01G2`, base of
    `S34ML01G200…` and `S34ML01G204…`), the width is `x8/x16`, the database's value for
    such parts.
  - **Result:** no other value changed:
    - 19 densities (Toshiba 16, Eon 3), with their capacity text and size with spare;
    - 20 block counts;
    - 11 pages per block (Macronix);
    - 11 cell types (XTX 8, ESMT 3);
    - 7 bus widths (SkyHigh).
    Parts with all core columns: 816 → 833 (72.7%). Stage 2: 498 rows.
- **More ID bytes: core data, step 1 (5.12.2026).** Of 264 parts without ID bytes, the
  text of the datasheet shows an ID for at most about 127. For the others it is in a
  figure, written in binary, or the text is garbled (Winbond `W25N02KW`).
  - **Micron READ ID tables, second layout** (`m60a`: no "Byte Options" heading). Where a
    page break cuts a byte's row, the bytes up to it are taken (at least two).
  - **Electronic signature tables** (ST, Numonyx: "NAND128W3A 73h"; x16 codes written
    as `0043h`): the maker code and the part's code.
  - **ID read timing figures** whose bytes are directly followed by the labels
    "Address, Maker code, Device code" (Toshiba: "90h 00h 98h 76h").
    - **Labels required:** Samsung's figures name the device code instead of giving
      it, and show the reserved byte `A5h` there. The first version read that byte for
      7 parts; checking it against their stored IDs caught it before use.
  - **ID rows with `x` wildcards** (Winbond: "W29N08GVxxAA EFh D3h 91h 95h 58h").
  - **The exact-fit choice among ID candidates** now runs after the part-number step.
    It needs the part's bus width, so an x16 code no longer also fits an x8 part
    (`S34ML01G200…`).
  - **Not added: Macronix SPI tables by orderable suffix.** The base part `MX35UF4G24AD`
    covers `-Z4I` (`B5h`) and `-Z4I8` (`F5h`), so its device ID isn't one value.
  - **Tested:** the readers agree with every stored ID they overlap (Micron 34, Winbond
    26, ST 2, Toshiba 1).
  - **Result:**
    - 40 ID cells filled: Micron 22, Numonyx 8, Spansion 4, Winbond 4, Toshiba 2.
    - 21 Micron IDs from the vendor source had two bytes; the datasheet tables give
      more, and replace them.
    - Two Spansion plane counts follow from the new IDs.
    - Parts without ID bytes went from 264 to 224.
- **Four more ID table layouts (5.12.2026).** New readers come after every existing
  one, for parts still without an ID:
  - **A column per density** (Macronix: "ID Codes 1Gb 2Gb 4Gb, Byte0-Manufacturer C2h C2h
    C2h, Byte1: Device ID A1h AAh ACh, …"): the column of the part's density. The
    existing column reader required a width in each header label.
  - **A device code per part number** (older Samsung: "Device Code K9K1208Q0C 36h
    K9K1208D0C 76h … K9K1216Q0C XX46h").
    - **x16 parts:** "XX" is the undefined upper byte of an x16 part, so the code is
      the low byte.
    - **Further bytes:** those the text names are added ("output the manufacture
      code(ECh), and the device code, Reserved(A5h), Multi plane operation code(C0h)").
  - **A row per supply voltage** in SPI Read ID tables (Dosilicon: "3.3V E5h B2 / 1.8V
    E5h 62"): the row of the part's voltage class.
  - **A row per part number with bare bytes** (GigaDevice: "GD9FU1G8F2D 3.3v x8 C8 F1 80
    95 43").
  - **Not added: byte sections labelled by part number** (Macronix SPI). They took bytes
    of the parameter page's ASCII model name (`4Dh` "M", `4Eh` "N") for ID bytes in 4
    parts.
  - **Tested:** the four readers agree with all 66 stored IDs they overlap.
  - **Result:** 25 empty ID cells filled (Samsung x16 10, Dosilicon 10, Macronix 3,
    GigaDevice 2); two GigaDevice plane counts follow from the new IDs.
    - **Longer Samsung IDs:** 22 `K9F1208` IDs from Samsung's support list had two
      bytes (`EC 76`). The datasheet gives four (`EC 76 A5 C0`), and replaces them, as a
      datasheet does a vendor source's value.
- **Samsung: one die for "Normal" parts, and planes from the array statement
  (5.12.2026).**
  - **One die.** Samsung's code information lists small classifications `F` ("SLC
    Normal"), `G` ("MLC Normal") and `T` ("SLC SINGLE") beside the die-stack codes
    (`K` "SLC Die Stack", `L` DDP, `H` QDP, `W` 4-die stack, …). Like mode `0`
    ("Normal") for the CE count, these are read as one die (`part_numbers/codes.csv`).
    - **Tested:** all 11 `F`/`G` parts whose LUN count was already known have 1, and
      all `F`/`G`/`T` parts have one CE, so the part-number check finds no conflict.
  - **Planes.** Older Samsung datasheets describe the array as a whole: "dividing the
    memory array into four 128Mbit separate planes". A new rule reads that statement
    when the datasheet makes exactly one:
    - the planes times their size must be the part's density;
    - the planes are divided by the part's LUNs × CEs, so both must be known;
    - it runs after the part-number step, which now supplies those for `F`/`G`/`T`
      parts.
    - **Not read:** mentions of planes in other senses. "Two planes are programmed
      simultaneously" describes an operation; the pointer areas "00h plane / 50h
      plane" aren't planes.
    - **Not filled:** `K9K1G08U0B`'s "eight 128Mbit separate planes" fits its 1 Gb,
      but `K` is a die stack with an unknown die count, so it stays empty.
  - **Result:** no value changed:
    - 65 `luns_per_ce` (1) for Samsung `F`/`G`/`T` parts;
    - 34 `planes_per_lun` (4) for `K9F1208`, `K9F1216` and `K9T1G08` parts.
- **Wording that kept rules from firing, mostly Winbond's (5.12.2026).** Four readers
  missed values because of how datasheets phrase them:
  - **Planes:** Winbond's parameter pages call byte 113 "Number of plane address bits",
    not "interleaved address bits". Both are read now. Before use, the wider wording
    agreed with all 325 stored plane counts it overlaps.
  - **Chip enable pin:** Winbond's pin lists write "#CE I Chip Enable". The single-CE
    rule now accepts `#CE`, and "I" or "Input" before "Chip Enable". It agreed with all
    201 stored CE counts.
  - **VccQ:** the "n/a" rule took `VIO` for a separate I/O supply. In these datasheets
    it is the absolute-maximum "Voltage Applied to Any Pin", so it no longer counts.
  - **ONFI version:** a parameter page whose revision field is `00h, 00h` claims no
    ONFI version, so `onfi_version` is `n/a` there. No part with a stored ONFI version
    has such a page.
  - **Result:** no value changed:
    - 120 `ce_count` (Winbond `W29N`);
    - 150 `planes_per_lun` (Winbond);
    - 309 `onfi_version` `n/a` (Winbond 166, Dosilicon 33, XTX 29, Etron 22, Alliance
      21, Macronix 18, …);
    - 348 parts with VccQ `n/a` (Winbond 150, Dosilicon 82, Longsys 24, Hynix 21, …).
    Stage 2 grew from 506 to 522 rows: plane rows that are now readable in datasheets
    for several densities (Winbond `W35N`, Micron, Alliance, ISSI, Etron) are asked, as
    for other per-device parameter-page values.
- **Columns that don't apply: `n/a` (user's decision, 5.12.2026).** An empty cell
  meant both "not known" and "doesn't apply". Cells where a column can't have a value
  for the part now hold `n/a`. The build sets them last, only in cells every other rule
  (and every hand-set value) left empty:

  | Column | `n/a` for | Evidence | Cells |
  |---|---|---|---|
  | `t_rc_ns`, `t_wc_ns` | SPI parts | interface: no RE#/WE# cycles (`calculated`) | 397 each |
  | `onfi_timing_mode` | SPI parts | interface: ONFI timing modes are parallel-bus timings (`calculated`) | 397 |
  | `onfi_timing_mode`, `onfi_version` | parallel parts whose datasheet never mentions ONFI or a parameter page | the datasheet | 96 each |
  | `spi_max_clock_mhz` | parallel parts | interface (`calculated`) | 749 |
  | `vccq_min_v`, `vccq_max_v` | parts whose datasheet never mentions VccQ, VDDQ or a separate I/O supply | the datasheet | 549 each |

  - **Result:** 3,230 cells; no value changed.
  - **Left empty:** cells where the column may apply but nothing states a value, for
    example VccQ of a part whose datasheet names a VccQ pin without a separate range.
  - **Formats:**
    - In the CSV it is the text `n/a`.
    - In JSON and CBOR it is the string `"n/a"`, in number columns too.
    - `build.py` accepts it in every column except `vendor`, `device_name` and
      `interface`. The review program accepts it as a value.
    - The tools treat it as "no number".
    - The demo parser reads all parts as before.
  - **Not changed:** 10 parallel parts have `onfi_version` 1.0 from their vendor
    source although their datasheet never mentions ONFI. Those values stay as they
    were (a source value is never replaced by `n/a`).
- **More ID bytes (5.12.2026).**
  - **Micron READ ID tables.** Micron prints its ID as a table, "READ ID Parameters
    for Address 00h", with a section per byte. Each section ends in hex values
    labelled by part number ("MT29F2G08ABAGA x8, 3.3V … 95h"), by density ("Byte
    value 2Gb … 90h"), or by nothing.
    - **Reading:** the value whose label fits the part is taken for each of bytes
      0–4. All five must be found, the first being Micron's maker code.
    - **Order:** this reader comes first, so its full ID wins over a shorter reading
      from the same datasheet.
    - **Tested:** where an ID was already stored, it agrees in every case. Three
      Micron IDs had only two bytes stored (`2C AA`, `2C AC`); the table gives all
      five.
  - **The one candidate that fits exactly.** Stage-2 ID questions list the ID rows a
    datasheet gives for several devices. With the CE count now known for more parts,
    the rule takes the one candidate that fits the part exactly:
    - its device code gives exactly the part's size per chip enable;
    - its width, voltage and 4th byte agree with the part (`utils/check_ids.py`).
  - **Still asked:** the base part numbers (`S34ML02G1`), whose x8 and x16 IDs both
    fit, and parts without a CE count.
  - **Result:**
    - 13 empty ID cells filled: Micron 9; Dosilicon `DSND8G08S3Q` 3 and Numonyx
      `NAND16GW3C4A` 1, both by exact fit.
    - 3 Micron IDs lengthened to five bytes.
    - The new IDs gave 4 LUN counts.
    - Stage 2 has 506 rows, 29 of them ID questions.
- **Dies and planes from the ID bytes; cycle times from "tRC/tWC" lines (user's
  decision, 5.12.2026).**
  - **ID bytes.** Samsung-style ID definitions, used by Samsung, Hynix, Toshiba, ISSI,
    Dosilicon and others, give the dies per chip enable in the 3rd byte (bits 1-0,
    "Internal Chip Number": 1, 2, 4, 8). They give the planes per chip enable in the 5th
    byte (bits 3-2, "Plane Number"). The stored ID bytes are decoded this way, to fill
    empty `luns_per_ce` and `planes_per_lun`:
    - only where the part's own datasheet defines these fields by those names;
    - only for parallel parts.
    - **Not used elsewhere:** Micron's and Winbond's 5th bytes don't follow this layout
      (decoding it gave 20 Micron and 14 Winbond plane counts that disagree with their
      datasheets). Their datasheets don't use these field names, so they're left out.
    - **Tested:** where the database already had the value, 49 of 51 agree. The other
      two were stored errors:
      - `S34SL02G2`'s 16 planes, fixed in the previous commit; the ID now gives 2;
      - `S34ML08G3` (below).
    - **Corrected in the next commit (planes):** the first version divided the plane
      number by the dies.
      - **Multi-die parts:** for multi-die parts the plane number means planes per die
        in some datasheets and planes per chip enable in others. For Dosilicon's
        two-die parts, plane count × plane size is one die. So planes are now decoded
        for single-die parts only.
      - **Limit:** at most 4 planes, as for parameter pages. ST's `NAND08GW3C2A` byte
        gives 8 planes of 4 Gb for an 8 Gb part.
      - **Result:** 32 plane counts filled by the first version are empty again
        (Dosilicon 13, Samsung 6, Toshiba 5, GigaDevice 4, Numonyx 3, SkyHigh 1).
    - **`S34ML08G3` (user's decision, 5.12.2026):** its parameter page gives 1 LUN,
      but SkyHigh's numbering chart ("Dual Die, 1CE") and its ID (2 dies) say 2 dies on
      one CE. A parameter page of a two-die part likely describes one die. The stored
      1 is kept, and the part's `notes` record the conflict (set by hand,
      `TODO/stage2/manual_values.csv`).
  - **"tRC/tWC" feature lines.** Micron's feature lists give both cycle times in one
    line: "tRC/tWC: 20ns (3.3V), 25ns (1.8V)", "20ns/20ns (3.3V), 30ns/30ns (1.8V)",
    or "25ns (MIN)".
    - **Which value:** the one for the part's voltage class, or an unlabelled one for
      all its devices. All such lines in the datasheet must agree. A line that gives
      only another class's value gives none.
    - **Filling:** only cells the AC table left empty.
    - **Tested:** this agrees with 4 of the 5 stored values it overlaps. The fifth is a
      contradiction in ESMT's own datasheet: `F59D4G81XB` has a line "tRC/tWC: 30ns"
      and an AC table giving 45 ns. The table's value stays.
    - **One more datasheet inconsistency:** Micron `MT29F8G08ABBCAH4` (1.8 V) now gets
      30 ns from its line, while its parameter page claims timing mode 4 (≤ 25 ns). The
      consistency check reports it as its 44th warning.
  - **Result:** 419 empty cells filled; no value changed:
    - `luns_per_ce` 131 (Toshiba 43, ISSI 22, Dosilicon 19, Samsung 14, Hynix 10,
      Numonyx 10, …);
    - `planes_per_lun` 117 (ISSI 22, Dosilicon 19, Toshiba 15, GigaDevice 14,
      Samsung 14, …);
    - `t_rc_ns` 85 and `t_wc_ns` 86 (Micron).
    11 more LUN counts, already filled with the same value by the part-number rule, now
    name this rule. Stage 2 has 510 rows.
- **Consistency check (5.12.2026).** `utils/check_consistency.py` checks each part's
  columns against each other. It runs on every push and at the end of each build.
  - **Errors:**
    - density against `datasheet_capacity`;
    - geometry: blocks × pages × page size equals the density, or for TLC/QLC up to
      20 % more;
    - size with spare;
    - spare per 512 bytes;
    - voltage ranges;
    - the order of an ECC pair in `t_r_us`;
    - bus width against interface;
    - plane, LUN and CE counts.
  - **Results:** the database passes all of them. Planting one error per check showed
    each one catching it. The one TLC part whose array is larger than its density
    (`MT29F512G08EBLKEB47`: 2224 blocks × 2112 pages × 16 KiB for 64 GiB, 12 % more) is
    within the TLC allowance.
  - **Warnings only: ONFI timing mode against `t_rc_ns`.** 43 parts state a timing
    mode whose read cycle is shorter than the datasheet's tRC (Winbond `W29N02GZ` and
    other 1.8 V `W29N` parts: mode 4, tRC 35 ns; ESMT: mode 3 with 45 ns, mode 5 with
    25 ns). Both values are as the datasheets state them, so this is reported, not
    failed.
- **One chip enable, from the pin list (5.12.2026).** A parallel part's `ce_count` is
  1 when its datasheet describes the chip-enable pin (CE#, /CE, nCE: "Chip Enable") and
  names no second chip enable anywhere (CE2, CE#2, CE1#, nCE2, /CE1, …). A device with
  two would show the second pin in its pin list, as every multi-CE datasheet in the
  collection does. The rule fills only cells still empty after the other rules (Micron's
  numbering chart, part numbers).
  - **Tested before use:**
    - It agrees with all 31 CE counts already stored for the parts it covers (Micron 17,
      Samsung 14).
    - None of the parts known to have several CEs passes it: their datasheets all name
      CE2.
    - Stacked devices with one pinout are single-CE, as their datasheets describe: Hynix
      `HY27UG…`/`HY27UH…` (each die decides from the top address bits whether it is
      addressed) and ISSI's 8 Gb DDPs (die selection by address).
  - **Order in the build:** the rule applies to parts that aren't SPI, rather than to
    parts marked parallel, since an interface may be filled later from the part number
    (Eon's three parts). The first build caught this before commit.
  - **Result:** 164 empty `ce_count` cells filled:
    - Dosilicon 49, ISSI 38, Toshiba 23, Hynix 16, Spansion 8, ESMT 7, Alliance 6,
      SkyHigh 5, XTX 5, Fidelix 4, Eon 3.
    - With the CE count known, Spansion's part numbers (dies) gave 4 `luns_per_ce`.
    - No value changed.
- **Parameter-page rows per device, and timing tables with a column per device
  (5.12.2026).**
  - **Rows labelled with part numbers.** Some parameter pages give a value per device
    in one row, each labelled with a part number:
    - Micron: "100 Number of logical units MT29F4G08ABBDA3W 01h MT29F8G08ADBDA3W 02h";
    - SkyHigh: "96-99 Number of blocks per LUN S34MS02G1: 00h, 08h, … S34MS04G1:
      00h, 10h, …".

    The reader skipped such rows. Now the value labelled with the part's own number (the
    label is the part number or its start, at least 8 characters) is taken. A row whose
    description is followed by a plain value isn't read this way, since its next labels
    belong to later rows.
    - **Timing mode and planes:** used directly.
    - **LUN count:** used only when it makes the page's geometry (blocks per LUN × LUNs
      × pages per block × page size × CEs) the part's density. Micron's page labels
      `MT29F16G08AJADAWP` with 4, the package's dies; Micron's chart gives 4 dies on 2
      CE#, so 2 LUNs per CE. That value was caught in review before commit.
    - **Unlabelled values on the same page:** with the part's own rows merged in, the
      geometry check for datasheets covering several densities (`page_fits`) now
      succeeds for parts it couldn't place. The page's unlabelled values (planes, timing
      mode) then apply to the part.
    - **Tested:** of the 138 stage-2 questions about such pages, 31 were resolved
      this way before the rule went in, every one with the value that had been
      asked.
    - **Found after commit (fixed 5.12.2026):** in SkyHigh's `S34SL01G2_02_04`
      datasheet, the extracted text of row 113 (interleaved address bits) runs into
      row 114, so `S34SL02G2:` stands before row 114's `04h`. The reader took that as
      2^4 = 16 planes. Its siblings' rows (`S34SL04G2: 01h`, and `S34ML02G2: 01h` in
      the ML datasheet) and the part's ID give 2.
      - **The fix:** interleaved address bits are plausible only up to 2 (4 planes) in
        any parameter-page row, and the consistency check allows at most 8 planes
        per LUN (it allowed 16).
      - **Result:** the cell is empty again. No other value had been read from such a
        row.
  - **Timing tables with a column per device.** Samsung's AC tables have a column per
    device under Min and under Max. The header names the devices twice ("Min Max
    Parameter Symbol Unit K9F1G08Q0A K9F1G08U0A K9F1G08Q0A K9F1G08U0A", or
    "1.8V 3.3V 1.8V 3.3V"), and the row gives "tRC 50 30 - - ns".
    - **The part's column:** a label that is its part number (`X` in a label stands
      for any character, as in `K9F12XXD0A`), its density, or a voltage in its Vcc
      range. All columns that fit must agree.
    - **Only clean headers:** a header whose labels don't repeat exactly isn't read.
      In `K9W8G08U1M`'s, text extraction puts the 3.3 V label before the 1.8 V one, and
      reading it in order would swap the values.
    - **Tested:** the reader gave the stored value for all 118 values it overlaps
      (`t_r_us` 47, `t_rc_ns` 42, `t_wc_ns` 29), with no disagreement. It only fills
      cells still empty after the other timing rules.
  - **Result:** 98 empty cells filled; no value changed:
    - `onfi_timing_mode` 56 (Micron);
    - `luns_per_ce` 21 (SkyHigh 11, Spansion 10);
    - `planes_per_lun` 8 (Micron 6, SkyHigh 2);
    - `t_rc_ns` 6, `t_wc_ns` 6, `t_r_us` 1 (Samsung).
    Stage 2 went from 551 to 517 rows.
  - **Not automated: the side of a parameter-page read time.** Where a datasheet also
    gives an ECC pair, the parameter page's tR matches the ECC-on side for GigaDevice
    (6 parts), Macronix (4), Toshiba (2) and XTX (1), but both sides for Micron (4 off,
    2 on), and neither side for 64 of 148 Winbond parts. Most of the 174 questions are
    for vendors with no such example (Alliance, Etron, Longsys, ESMT, ISSI). A rule per
    vendor would rest on too few cases, so these stay in stage 2. A reader for feature
    lines giving both sides ("25µs with ECC disabled; 70µs with ECC enabled") found only
    3 parts, one of them from interleaved text, so it wasn't added either.
- **Part numbers decoded with the vendors' numbering charts (user's decision, 4.12.2026).**
  Most datasheets print a chart of how the part number is built. The charts are written
  down as tables in `part_numbers/` (`schemes.csv`: a pattern per numbering scheme, with
  the chart's datasheet and page; `codes.csv`: what each code means).
  `utils/decode_part.py` decodes a part number with them (see principle 3).
  - **Read from each chart as printed:**
    - Codes are entered only as the chart states them. A chart saying "Serial NAND Flash"
      without "SLC" gives no cell type (XTX). A code another family's chart defines
      isn't carried over.
    - Where the chart gives a nominal voltage only ("L = 3.3V": ISSI, Etron, Dosilicon),
      or the vendor's charts give different ranges for one code (XTX `26Q`: 1.65–1.95 V
      in some, 1.7–1.95 V in others; GigaDevice SPI `R`: 1.7–2.0 V), only the nominal
      voltage is recorded. It is used for checking, and to choose among ranges a
      datasheet states (below), never turned into a range.
    - ST's charts use the voltage letter for VDD in families A, B and F, but for VDDQ in
      family C, so family C has its own scheme.
    - Macronix's charts state "Mode A: 1 die, 1 CE#" for `MX30` and "2 dies, 1 CE#" for
      `MX60`.
    - Micron's charts differ by generation (2004–2007: classification, voltage,
      generation; later: level, classification, voltage, interface), so each has its own
      scheme. Voltage `C` gives Vcc 2.7–3.6 V with a separate 1.8 V VccQ.
  - **Covered:** 894 of 1146 parts, from 25 schemes (Alliance, Dosilicon/Fidelix, Eon,
    Etron, GigaDevice, ISSI, Longsys, Macronix, Micron, SkyHigh/Spansion/Cypress,
    Samsung, ST/Numonyx, Winbond, XTX).
  - **Not covered:** Hynix, Toshiba/Kioxia and ESMT, whose datasheets have no numbering
    chart.
  - **Samsung (added 4.12.2026):** its datasheets have no chart either, but the user
    provided Samsung's *NAND Flash Code Information*, a three-page part-number decoder
    last updated August 2009 (`datasheets/K9F2G08U0B-PIB0-name-decoder.pdf`; the PDF
    was saved in April 2010). It gives the `K9` scheme:
    - **Cell type:** small classification, `F` = SLC, `G` = MLC, … "3bit MLC" and
      "4bit MLC" aren't entered, since they would need translating to TLC/QLC; no
      Samsung part in the database uses them.
    - **Dies:** only where the code gives a number (DDP 2, QDP 4, ODP 8, "4 Die Stack"
      4); "Die Stack" alone and "DSP" give none.
    - **Width, Vcc range** (VccQ for code `S`), and **CE count** from the mode digit:
      `1` dual nCE, `4`/`5` quad nCE, and so on.
    - **Mode `0`:** the decoder calls it "Normal", beside the multi-CE modes; it is read
      as one CE#. That reading was checked against all 145 Samsung datasheets in the
      collection: none of the 116 mode-0 parts has a second chip enable of its own, and
      all 29 mode-1 and mode-5 parts have one.
    - **Agreement with the stored values:** the decoded values match everywhere the
      database already had them: Vcc range and density for all 145 parts, width for
      139, cell type for 45.
    - **Result:** 272 empty Samsung cells filled, none changed: `ce_count` 145,
      `cell_type` 100, `luns_per_ce` 21 (DDP, QDP and 4-die-stack parts, dies divided by
      CEs), `bus_width` 6. Stage 2 went from 557 to 551 rows (the 6 width questions).
  - **Checked first:** where the database already had the value, the decoded value agrees
    in every case, about 3,000 comparisons: width, cell type, Vcc, density, dies and CE
    count, interface. `decode_part.py --check` repeats this on every push.
  - **How the build uses it:**
    - After every datasheet rule, a decoded value fills an **empty** cell; it never
      replaces one.
    - The rule is `part number: <scheme> numbering chart`, with the chart's datasheet and
      page.
    - A nominal voltage picks, among the supply ranges a datasheet for several devices
      states, the one range containing it (stage-2 `vcc` questions).
    - Dies, with a known CE count, give `luns_per_ce`.
    - Review questions answered this way leave the stage-2 list.
  - **Result:** 143 empty cells filled; no value changed:
    - `cell_type` 28 (GigaDevice 16, Winbond `W25N02KW` 10, Etron 2);
    - `ce_count` 28 (Macronix 21, GigaDevice 6, Micron 1);
    - `bus_width` 23 (ST 7, Spansion 7, Micron 5, Eon 3, Dosilicon 1);
    - Vcc ranges 21 (ISSI 8 and Dosilicon 1 by voltage class, Alliance 6, Micron 6);
    - `luns_per_ce` 13;
    - VccQ ranges 3 (Micron);
    - `interface` 3 (Eon).
    Stage 2 went from 589 to 557 rows. Still asked:
    - the base part numbers (`S34ML02G1`, Samsung, Hynix), which don't encode the width;
    - Etron's two parts, whose 3.3 V class fits both of the datasheet's ranges.
- **A time a datasheet for several devices gives once (user's decision, 4.12.2026).**
  A feature-list time (program, erase, read or read cycle) in a datasheet covering several
  voltages or densities was left for review, since it might be one device's. It now applies
  to all of them when it is the only value given:
  - the feature list states one value for it, not tied to a device;
  - no timing-table row of its symbol, anywhere in the datasheet, says otherwise. Read
    and cycle times: every number in such a row must be the value. Typical times: the
    value must be in the row, and every other number at least as large. A row labelled
    Max only doesn't contradict a typical time;
  - a read time also agrees with the parameter page's tR, when there is one;
  - the feature line doesn't go on to say "with ECC enabled / disabled". Such a value is
    one side of a pair, not a plain time.
  - **Tested before use:** of the 380 times held back this way, 298 are now filled, or
    credited to this rule; the checks keep 82 back (some of those are filled by a later
    rule, from the timing table).
    Among them:
    - Samsung `K9K2G08U0A`: features 300 µs, AC table typ 200 µs.
    - GigaDevice `GD5F…M7`: 320 µs, which is the ECC-on program time; the table gives
      300 µs without ECC.
    - Micron SPI: 25 µs, against the parameter page's 70 or 80 µs.
    - Tables with a column per device (`tRC 50 30`).
  - **Caught in review, first version:**
    - **Digits in row labels:** a row label with digits wasn't read ("tR Read Busy time,
      512Mb, 1Gb Max 12 15 us"), so the feature value 12 µs went to both Hynix
      `HY27US08121M` (512 Mb) and `HY27UA081G1M` (1 Gb).
    - **Similar symbols:** `tPROG_ECC` rows and conditions ("tRC < 30 ns") were read as
      rows of `tPROG` / `tRC`.
    - **ECC wording:** "25 µs with on-die ECC disabled; 70 µs with ECC enabled" (ISSI, three
      Micron SPI datasheets) was stored as a plain 25.
    - All were fixed before anything was committed.
  - **An older error found on the way:** the timing-table read-time rule took the last
    number of "Max 12 15 us", 15 µs, for both Hynix parts above. Two different numbers
    after a "Max" label are a column per device, so that row now gives nothing. The two
    parts' read times went back to stage 2 (their datasheets give 12 µs for 512 Mb and
    15 µs for the 1 Gb dual-die part).
  - **Result:** 212 empty cells filled:
    - `t_prog_us` 97 (Dosilicon 33, Spansion 16, Numonyx 15, SkyHigh 10);
    - `t_bers_ms` 80;
    - `t_rc_ns` 21;
    - `t_r_us` 14.
    86 more cells already held the same value from a later rule; they now name this
    rule. No other value changed. Stage 2 went from 914 to 589 rows.
- **`ce_count` of SPI parts (user's decision, 4.12.2026).** The SPI interface has a single
  chip select (CS#), so every SPI part has `ce_count` 1, marked `calculated` (principle 4).
  This filled 381 cells; the 16 already filled were 1.
  - **Multi-die parts:** a part with several dies on that one CS# line selects the die
    by command. Its `notes` say that the dies share one CS# line.
  - **Which parts:** the multi-die parts are those whose `luns_per_ce` is above 1, all
    from ONFI parameter pages or Micron's numbering chart. That is 44 parts: Winbond
    `W25N02JW`, `W25N04KV`/`KW`, `W25N08LV`/`LW` (38), ISSI `IS37/38SM*04G8B` (4) and
    Micron `MT29F8G01AD*` (2). Their datasheets describe a stack of dies with die
    selection by command; the kernel also drives `W25N02JW` and `W25N04KV` as two dies.
  - **Not multi-die:** ESMT's 2 Gb `F50L2G41KA` mentions "Dual Die Stacked Operation"
    only for its stacked variants; the part itself is one die.
- **`oob_size_b` is the physical spare (user's decision, 1.12.2026).** For parts with
  on-chip ECC, the spare including the ECC's parity bytes, as seen with the ECC disabled;
  this is what the ONFI parameter page and Linux give.
  - **Where the database had the usable size:** only where a datasheet states both. In
    Macronix's `…GE4AD` datasheets a table gives page + spare with ECC enabled and
    disabled (`2048+64` / `2048+128`). A new rule takes the ECC-disabled column for the
    part's density, before the feature list's statement (which gives the usable size).
    `W25N01KV` had Winbond's list's 64; its parameter page gives 96.
  - **Parameter pages with `84~85`:** offsets written with `~` (Winbond, Alliance, Etron)
    are now read. A parameter page holds one device's geometry, so its page size, spare
    and pages per block replace a vendor list's values only in a datasheet for one
    device.
    - **Caught in testing:** without that guard, Alliance's datasheets for several
      densities gave nine 1, 2 and 4 Gb parts the 8 Gb device's 4096-byte page (and
      another device's spare). The first rebuild with `~` did this; the guard undid it
      before anything was committed.
    - The newly read pages also gave 18 LUN and plane counts (1 and 1) for Alliance and
      Etron parts, through the existing per-device rule (the page geometry must fit the
      part). The kernel's entry for `AS5F34G04SND` agrees.
  - **Checked:** where the parameter page's spare is readable and the part's page size
    matches, it agrees with 578 of 583 stored spares. The other 5 (Alliance 8 Gb, Etron
    `EM73D044VCR-H`, `EM73E044VCG-H`) are in datasheets for several devices whose
    parameter page is another device's; they keep their product-table values. Etron and
    Alliance product tables give each orderable its own page size (`2048+64` or
    `2048+128`, by ECC strength), so those values were already physical.
  - **Result:** 7 spare sizes changed to the physical one: Macronix `MX35LF2GE4AD`,
    `MX35LF4GE4AD`, `MX35UF1GE4AD`, `MX35UF2GE4AD`, `MX35UF4GE4AD`, and `W25N01KV` (2
    parts), with their size including spare. In the Linux report, the kernel's
    `MX35UF…GE4AD` and `W25N01KV` entries now agree with the database; its
    `MX35LF2GE4AD` and `MX35LF4GE4AD` entries use the usable size, although their
    datasheets have the same table.
- **Read time with and without on-chip ECC (`t_r_us` as `off;on`).** Parts with on-chip
  ECC state two read times. At the user's decision (30.11.2026) both are stored,
  separated by `;`: the time with on-chip ECC disabled first, then enabled (`25;60`). A
  side the datasheet doesn't state is left empty (`;280`). A single value is a read time
  the datasheet gives without telling ECC on from off. In JSON and CBOR a pair is an array
  `[off, on]`. The format is described in `docs/database_structure.md`.
  - **Rule:** the timing table's read-time rows: symbol (`tR`, `tRD`, `tRD1`/`tRD2`,
    `tR_ECC`, `tRD_ECC`), the row's label, up to three columns (min, typ, max) and µs.
    The maximum is taken, as for the other read times. With three columns it is the
    third, and a row with a blank there gives none; with one or two, the last.
    - A row is "ECC on" when its symbol says so (`tRD2`, `…_ECC`) or its label does
      (with ECC, ECC enabled, ECC ON). It is "ECC off" when its symbol is `tRD1` or its
      label says without ECC or ECC disabled.
    - An unlabelled `tR` / `tRD` row is the ECC-off time when the datasheet also has an
      ECC-on row.
    - Each side must have one value in the whole datasheet, and off must be shorter than
      on.
  - **Without an ECC row:** a single plain `tR` / `tRD` value in the timing table fills a
    read time still empty after the feature list, unless the datasheet mentions ECC
    beside a read time at all.
    - **Tested:** this agreed with 245 of the 246 read times already stored. The one
      exception is `HY27UF082G2A`, whose datasheet gives 25 µs in its features, 20 µs in
      its AC table, and a revision note changing tR from 25 to 20. The feature-list
      value stays, as for other contradictions.
  - **A bug caught in review:** the first version took the last number of a row, which
    for `tRD - 70 - us` (Min, Typ, Max) is the typical time. It now reads by column, and 4
    such values (Etron, Alliance) stayed empty.
  - **Result:** 445 read times filled: 176 pairs (Winbond 148, GigaDevice 12, Micron 6,
    Macronix 4, XTX 4, Toshiba 2) and 269 single values. `t_r_us` stage-2 rows went from
    257 to 188.
  - **Parameter-page read times stay in stage 2:** where both are known, the ONFI
    parameter page's tR is the ECC-on time in some datasheets (Macronix, Toshiba, XTX)
    and the ECC-off time in others (Micron). On its own, it can't be given a side.
  - **Format checks:** `build.py` accepts a number or a pair in `t_r_us`, and so does the
    review program. `nandsim_cmd.py --delays` uses the ECC-off time, since nandsim has
    no on-chip ECC.
- **Block counts calculated (84).** As principle 4 now allows, where the datasheet states
  density, page size and pages per block but not the number of blocks. They are filled
  last, after the other rules have completed the geometry.
- **Kernel and database geometry compared (12 parts, from `docs/linux_spi_nand_missing.md`).**
  Each was checked in the part's datasheet:
  - **Database right, kernel entry from another die:**
    - Toshiba `TC58C…HQAIE` (6): the datasheet states `(2048 + 64) bytes`, and the
      parameter page gives 40h = 64. The kernel matches their ID to the HRAIG parts and
      uses 128.
    - `MX35LF1GE4AB Z4IG`: the datasheet states `(2048+96)`, and the parameter page 96.
      The kernel's `MX35LF1GE4AB` entry uses 64.
  - **Not decided: usable spare or physical spare.**
    - Macronix `MX35UF…GE4AD` (3): a table gives 2048+64 with ECC enabled and 2048+128
      with ECC disabled. The database has the first; the kernel and the parameter page
      have the second.
    - `W25N01KV`: 64 user spare bytes plus 32 of ECC parity; the parameter page gives 96,
      the kernel 96, the vendor's list 64.
    - Decided by the user (1.12.2026): `oob_size_b` is the physical spare. See the next
      entry.
- **ID bytes from more table layouts, and an ID check.** 174 ID bytes filled, and 3 wrong ones
  corrected; no other cell changed. `id_bytes` went from 476 empty to 302.
  - **New readers** (in the order they are tried, after the existing ones):
    - **Device ID per orderable number** (Alliance, Etron SPI `ID Definition Table`: a
      device ID row per orderable number). The row of the part's own number is used: the
      number itself, or followed by `-` (never a longer sibling such as `…SNDB`). 30 filled.
    - **Labels spanning rows** (SkyHigh, Spansion, Dosilicon, Fidelix): density, width or
      voltage written once for a group of rows, beside the middle one. In the layout text
      each row takes the label of the nearest line carrying one, only when that line is
      strictly the nearest; the one row whose labels all fit the part gives the bytes. 25
      filled.
    - **A column per device** (Macronix `ID Codes`, ISSI `X8 X16`): the column whose
      heading fits the part, and no other. 3 filled.
    - **Rows labelled 1st, 2nd, 3rd …** (Toshiba `Code table`, XTX):
      the same rules as the `Byte 0, Byte 1` rows. A table whose rows state no density,
      voltage or width is used only in a datasheet for one device (a Samsung datasheet for
      a 1.8 V and a 3.3 V part lists only the 3.3 V device code, caught in testing). 86
      filled: Toshiba 55, XTX 31.
    - **Longsys `JEDEC ID` table** (maker code, byte 1, byte 2), only in a datasheet for
      one density. 6 filled.
  - **Formats now read** by every ID rule (the existing ones filled 24 more with them:
    GigaDevice 14, ISSI 4, Dosilicon 2, Fidelix 2, ESMT 2): `C8H` (GigaDevice writes `H`), 16-bit words for x16 parts
    (`00F8h` → `F8`), and the vendors' other maker codes: ISSI `9D` (its own, beside `C8`
    of partner dies), ESMT `8C`, Fidelix `F8` (beside the Hynix-compatible `AD`).
  - **Tested first:** every reader was run on all parts. Where a part already had an ID,
    the reader agreed with it, apart from the cases below.
  - **Three wrong IDs corrected (Etron).** A datasheet for two parts of the same density
    (e.g. `EM73D044VCO-H`, device ID 3Ah, and `EM73D044VCR-H`, 41h) gave both the first
    row's ID through the address/value rule, which judged "one device" by density only.
    That rule now applies only when the table names one device; the orderable-number
    reader gives `EM73D044VCR-H` `D5 41`, `EM73E044VCG-H` `D5 42`, `EM78F044VCA-H` `D5 8D`.
  - **ID check (`utils/check_ids.py`, run at the end of every build).** It decodes each
    parallel part's ID the way Linux does and compares it with the part's columns:
    - the maker code is one of the vendor's;
    - the classic device codes (`F1h`, `DAh`, `DCh`, `D3h` … and their 1.8 V and x16
      forms) give voltage class, width and the size of one chip enable (the part may be
      2, 4 or 8 times that);
    - the 4th byte gives page, spare and block size and width. This is checked only for
      parts with 8 or 16 spare bytes per 512, since larger spare areas use vendor layouts
      (on Micron MLC parts, bit 6 isn't the width).
    - **Tested:** on the database before this change, these rules agreed with every stored
      value they apply to (319 device codes, 170 4th bytes). On the database from before
      the Winbond width correction below, they flag 104 of its 108 parts. After this run:
      no conflicts, the new IDs included.
  - **Still empty:** 302 parts. Most are in datasheets whose ID table gives a device code
    per part and option bits per byte (Micron's `Device ID and Configuration Codes`), or
    in old Samsung datasheets that list the device codes in a diagram; these need a
    person, or a reader per layout.
- **Winbond parallel bus width corrected from the ordering chart.** Winbond's purchasing
  guide gives `16bit` in its I/O column for almost every W29N part. But each datasheet's
  ordering chart gives the letter after the version as voltage and bus width (V and Z:
  x8, W: x16).
  - **Rule:** the part's own letter is decoded with its datasheet's chart.
  - **Check:** for all 120 W29N parts with a 4th ID byte, the chart's width matches that
    byte's bus-width bit (bit 6: 95h = x8, D5h = x16).
  - **Change:** 108 parts go from x16 to x8, since the datasheet wins (principle 3).
    The 8 x16 parts (W29N…W) and the 8 already x8 stay as they were.
  - **How it was found:** the nandsim utility below would have given these parts
    `bus_width=16`.
- **One-device tables need a one-device datasheet, judged by every part it names.**
  Three rules use a table that belongs to one device, trusting it only in a datasheet
  for a single density: ID tables with a single row or with address/value pairs, and
  the per-device parameter-page fields (LUNs, planes, timing mode).
  - **The error:** whether a datasheet was single-density was judged only by the parts
    linked to it. When the July 2020 Alliance datasheet arrived, the 1, 2 and 4 Gb parts
    moved to it, and the January 2026 family datasheet was left with only its 8 Gb
    parts. It then looked single-density, and `AS5F18G04SND` was given the ID of
    another device from its address/value table. This was caught before any commit.
  - **The fix:** for these three rules, the densities also include the parts the
    datasheet names but which are linked to another document (the matcher's
    `also_named_in`, in `TODO/stage1/4_review_choice_of_datasheet.csv`).
  - **Timings are unchanged:** the timing rules still judge by the linked parts. The
    S34ML08G1 datasheet names the S34ML04G1 (its die), but its features describe the
    08G1 itself.
  - **Effect:** only the LUN count of `MX30LF2G18AC` is no longer filled. Its
    parameter page can't be shown to describe its own die, so it goes to stage 2.
- **Values not certain enough: `TODO/stage2/check_values.csv`.** One row per part and
  column where the datasheet gives candidate values, but the rules above didn't settle
  one.
  - **Contents:** `candidates`, `stated_as` (where they were read) and `reason`.
  - **Answering:** a value written in `value` is applied on the next build, recorded in
    `filled_from_datasheets.csv` as "confirmed by hand (TODO/stage2/check_values.csv)",
    and kept from build to build.
  - **Formats:** `vcc` as `min-max`, and `page_size_b+oob_size_b` as `page+spare`.
- **Third run (block count, ID bytes, timings):** 2,677 cells filled in all, and 1,821
  rows left in stage 2.
  - **New fills:** block count 376, ID bytes 103, tPROG 256, tBERS 248, tR 73, tRC 62.
  - **Check:** still only one geometry mismatch, the B47T die (below).
- **Source paths.** After the user moved the vendor folders into `vendors/`,
  `build_database.py` reads them from there. Two files had gained extensions
  (`slc-parallel.html`, `Spansion-from-Mouser.pdf`). The Micron and Winbond readers skip
  the `devices.csv` they now share a folder with. The rebuild reproduced the committed
  vendor files byte for byte before anything new was filled.
- **Values set by hand.** `utils/review_tui.py`, a terminal program kept in the repository, walks through
  `TODO/stage2/check_values.csv`.
  - **Review rows:** for each row it shows the part, the candidates, where they were
    read, the reason, and the part's other fields. A candidate or a typed value goes
    into the row's `value`.
  - **Any field of any part:** it can also set these. Such values go to
    `TODO/stage2/manual_values.csv` (vendor, part, column, value, note), which the build
    applies last, so a value set by hand wins over every source and every datasheet rule.
    It is recorded in `filled_from_datasheets.csv` with rule "set by hand"; the note stays
    in `manual_values.csv` (local).
  - **Validation:** the program refuses values in the wrong form (a non-number in a
    number column, ID bytes not in hex pairs, an unknown cell type or width).
  - **Saving:** both files are written through a temporary file on every change.
  - **Overwriting is opt-in.** By default the program only fills empty fields, or
    changes values set by hand earlier.
    - **`--overwrite`:** started with this flag (and optionally `--vendor` or `--part`),
      it browses the parts themselves rather than the review rows. Each field is shown
      with where it came from: the vendor's source, a datasheet page and rule, or by hand.
      Any field can then be changed, including values already filled.
    - **Either way,** the value goes to `manual_values.csv` and wins over every source.
- **TODO layout.** At the user's request, `TODO/` has two stages, both described in
  `TODO/README.md`, which the build writes:
  - `stage1/`: the datasheet matching;
  - `stage2/`: this list.
- **Second run (Vcc added):** 442 more cells: Vcc for 221 parts. `vcc_min_v` went from
  375 empty to 154.
- **First run:** 1,143 cells filled.
  - **By column:** pages per block 396, page size 204, spare size 204, total size with
    spare 206, cell type 133.
  - **Check:** after the run, exactly one part has blocks × pages × page size ≠ density:
    `MT29F512G08EBLKEB47T3WC1-M`, a 3D TLC die whose datasheet states 2112 pages per block.

## Datasheets (`datasheets/`, `device_to_datasheet.csv`)

- **Where they came from:** the PDFs in `datasheets/` were collected separately and added
  to this folder: first 238 files named `Vendor__name__hash.pdf`, then more with plain names
  (e.g. `KIOXIA_TC58BVG0S3HBAI4_REV2.00_E20191001C.pdf`). A file's vendor is its `Vendor__`
  prefix; for other names, the first vendor named in the file name (a name starting with
  "ST " is ST), else on its first page, else the only vendor the document names (even
  once), else the vendor named most often in it (at least 3 times).
  For example, `61d046cddaeaefabcd6ff5b192edd57a.pdf` is an XTX datasheet. Both `.pdf` and
  `.PDF` files are read.
- **How parts are matched to them** (`lib/match_datasheets.py`, run by `build_database.py`):
  - The text of each PDF is extracted with `pdftotext` and cached in `text_cache/`. It is
    extracted again whenever the PDF is newer than its cached text, e.g. a file replaced
    under the same name, or cached while its upload was still in progress.
  - **Distributor pages are skipped.** Pages a distributor appended to a datasheet, such
    as an X-ON Electronics advert listing similar but unrelated parts, aren't read.
    Neither are the Mouser pricing pages appended to some PDFs, which
    list orderable numbers Mouser sells under that datasheet. They aren't the vendor's
    statement; for example, Mouser lists the BGA part `TC58BVG1S3HBAI6` on the TSOP
    datasheet of `TC58BVG1S3HTAI0`. Parts that matched only through such a page were
    rechecked against the datasheet itself. `MT29F4G08ABBFAH4-AAT:F` and `-AIT:F`
    are confirmed by hand from that datasheet's part-number chart.
  - **Which files count as datasheets:** a file counts only if its text is readable and it
    has at least two of: AC characteristics, DC characteristics, absolute maximum ratings,
    Read ID. Selection guides, brochures, product lists, web-page printouts and application
    notes don't count. The headings may also read "AC/DC *Electrical* Characteristics" and
    "Read *JEDEC* ID" (FORESEE's wording). Without this, two FORESEE datasheets weren't
    recognised; allowing it changed no other match.
  - **What goes into `device_to_datasheet.csv`:** a part gets a datasheet only on firm
    evidence:
    - **exact:** the datasheet names the part number itself, outside its revision history.
      A part number followed by a code in parentheses counts as one part number, because
      ESMT writes the part `F50D1G41LB(2M)` as `F50D1G41LB (2M)`, and
      `F59D1G81LB / F59D1G161LB (2M)` gives the code to both parts. Combined part numbers
      with alternatives in parentheses are expanded: Hynix's `HY27US0812(1/2)B` names
      `HY27US08121B` and `HY27US08122B`, and `HY27(U/S)S(08/16)121A` names four parts.
      This applies only to parentheses containing `/`, up to 16 combinations;
    - **orderable:** the part is a base number, and the datasheet lists orderable part
      numbers that start with it. Numbers that belong to a longer part in the database
      don't count. For example, `AS5F12G04SNDC-…` numbers are the C-die part
      `AS5F12G04SNDC`'s, not orderable numbers of `AS5F12G04SND`.
    - **exact beats orderable:** if any datasheet names the part itself, only those
      datasheets compete. Ones listing only longer numbers starting with it are not
      considered. For example, `XT26Q01DWSIGA` keeps its own XT26Q01D datasheet, not the
      XT26Q01D-B datasheet that lists `XT26Q01DWSIGA-B`.
    - **Winbond 13th-code "G" (renewable energy):** many Winbond parts in the purchasing
      guides have a 13th character "G" after a normal 12-character number. Examples are
      `W25N02KWZEIRG` (base `W25N02KWZEIR`) and `W25N02LWCBIGG` (base `W25N02LWCBIG`).
      The datasheets list only the 12-character numbers. Winbond's
      [2026 Code Storage Flash product selection guide](https://www.winbond.com/export/sites/winbond/product-selection-guide/file/2026-Product-Selection-Guide-Winbond-Code-Storage-Flash-Memory.pdf)
      explains it in its section on renewable-energy products: a part made with renewable
      energy carries a G as the 13th character of its number.
      The electricity used to make the part came from renewable energy; the device
      itself is the same. It is not the "G" option letter within the 12-character number
      (e.g. the G in `W25N02LWCBIG`). This was first suggested by ChatGPT and then
      checked against Winbond's guide.
      - **Rule:** a Winbond part of 13 characters ending in "G" takes the datasheet and
        revision of its 12-character base part, if the base part has one and the part has
        no datasheet of its own. `how_matched` then says "datasheet of <base>: …".
      - If the base part has no datasheet, the "G" part stays on the find-later list
        with it.
  - **Same vendor family only:** the file's vendor prefix must belong to the part's vendor
    family: Toshiba/Kioxia; Spansion/Cypress/Infineon/SkyHigh; ST/Numonyx/Micron;
    Longsys/Lexar; Dosilicon/Fidelix (Dosilicon took over Fidelix's NAND line); otherwise
    the vendor itself.
  - **Weaker evidence stays out of the CSV.** It is listed in `docs/datasheet_report.md` as
    *unsure*:
    - a family pattern such as `W29N01HVxxNA`;
    - only a shorter base number of the part;
    - a mention only in the revision history;
    - another vendor's document.
  - **Choosing among several datasheets:**
    - Identical copies (same text under different file names) count as one document.
    - Distinct documents are ranked:
      1. those that name the part on their first page;
      2. those that name it most often;
      3. the newest revision in its file name;
      4. the newest document date (the date repeated in its page footers);
      5. the file name, so that the result never depends on chance.

      Revision comes before date because two documents can be different variants rather
      than revisions. For example, Macronix's `MX30LF1G18AC J Grade` datasheet is dated
      after the standard MX30LF1G18AC v1.2 datasheet.
    - Only then, among the copies of the chosen document, is the file whose name is
      closest to the part number recorded. File-name similarity never decides between
      different documents.
    - The other documents are listed in the report.
  - Datasheets from the vendor folders (ST, Numonyx, Cypress, Toshiba/Kioxia, Samsung,
    Fidelix) are kept as they were, with `how_matched` = "source datasheet (vendor folder)".
- **`datasheet_rev`** is empty for files from `datasheets/`. Their revision isn't read from
  the document, and the file names aren't a reliable source for it.
- **`docs/datasheet_report.md`** is regenerated on every build. It lists:
  - the unsure candidates, grouped by datasheet;
  - parts named in more than one datasheet;
  - **missing parts to find on the Internet**, per vendor;
  - unreadable PDFs, with the parts their file names suggest;
  - files that aren't datasheets, identical copies, and datasheets that match no part.
- **Bulk review of `TODO/stage1/check_unsure.csv` (249 open rows; 52 yes, 176 no, 21 left
  open).** Done at the user's request ("only if possible"). The user then had the 176
  "no" parts **removed** for now (`DROPPED` in `build_database.py`, reason naming the
  datasheet ruled out). They may be added later; their `check_unsure.csv` rows were
  deleted with them. The 21 open rows (16 W35N01JW parts, 5 MT29F1G08ABAEA…`:E` parts)
  were then **set aside**: moved to `TODO/stage1/check_unsure_later.csv` (not regenerated by the
  build) and their parts removed from the database for now (`DROPPED`, reason "set aside
  …"). To bring one back, delete its `DROPPED` line and put its row, answered, back into
  `TODO/stage1/check_unsure.csv`. Each part was decoded against
  the **ordering / part-numbering chart of its own candidate datasheet**. "yes" means every
  code of the suffix is in that chart; "no" means at least one code isn't, or the
  datasheet names only other orderable numbers and has no chart. Where the extracted text
  hid a field, the chart page was rendered and read.
  - **Winbond (106 no, 16 open):**
    - Every candidate uses a code its chart lacks:
      - temperature A or K (automotive), where the W25N01GV, W25N01JW, W25N02JW,
        W25N512GV and all W29N charts have only I and J;
      - temperature I, where the W35N02JW/W35N04JW chart has only A and K;
      - option R or U, where W25N01KV and W25N02KV have only E;
      - last letter F, where W29N08GV…AA has only A;
      - last letter A, where W29N02GZ/GW…BF has only F.
    - The 13-character "…G" forms follow their 12-character base.
    - **Open:** the 16 W35N01JW parts. `W35N01JW_Datasheet_Brief.pdf` is a brief with no
      ordering chart or temperature grades, so their suffixes can't be decoded either way.
  - **Toshiba / Kioxia (14 no):** each datasheet names only its own orderable numbers (e.g.
    `TC58NVG2S0FBAI4`, `TC58CVG0S3HRAIG`/`HQAIE`) and has no numbering chart. Other
    package or option codes (`…TAI0`, `…HRAIF`, `…TAK0`) are therefore not covered, the same
    reading as for `TC58CYG1S3HRAIF` above.
  - **Macronix (2 no):** `MX30LF1G28AC` and `MX35UF8GE4AD` are densities that aren't in the
    ordering table of the datasheet they were matched to (MX30LF2G/4G28AC; MX35UF1G/2G/4GE4AD).
  - **Micron (34 yes, 31 no, 5 open):**
    - **yes:**
      - M60A `MICTS06228-1.pdf` Rev. Q: 15 MT29F4G/8G…DA parts. None is among the parts
        its revision history lists as removed.
      - M70A `MICT-S-A0030147335-1.pdf`: 4 MT29F4G08ABAFA parts.
      - M79A `MT29F2G08ABAGAH4.pdf`: 10 parts. "-ITE" is IT plus special option E =
        internal ECC enabled.
      - Micron 8Gb Rev C: the 3 `-IT:C` parts.
      - SPI: `MT29F2G01ABAGDWB-IT:G` and `MT29F2G01ABBGDWB-IT:G` (M79A 3.3 V / 1.8 V; the
        chart lists no feature-set values, but its own example number shows "G … :G"), and
        `MT29F4G01ABAFDWB-IT:F` (M70A 3.3 V).
    - **no:**
      - 10 die / wafer parts (`…M70A3WC1`, `…M68M3WC1L`, `…M79A3WC1L`, `…L73A3WC1L`,
        `…M71M3WC1L`, `…M78A3WC1L`): no chart has die codes.
      - Automotive or "1" (Cu leadframe) parts where the chart has only commercial / IT:
        `MT29F2G16ABBEAHC.pdf`, M72A `MT29F32G08AFACA.pdf`, and Micron 8Gb Rev C.
      - 5 discrete parts matched to the 149-ball NAND+LPDDR4 MCP datasheet: its chart
        decodes only MCP numbers, and it names discrete parts only as cross-references.
    - **Open:** 5 MT29F1G08ABAEA…`:E` parts. In the M68M chart (`MT29F1G08ABAEAWP.pdf`)
      every code decodes except the design revision: the chart lists no values for it, and
      its example shows ":D".
  - **Numonyx (18 yes, 23 no):** decoded with each ST/Numonyx `Ordering information scheme` table.
    - **yes:** the N (TSOP48) and ZA (VFBGA63/55) packages with temperature 6 and option E,
      e.g. `NAND02GW3B2DN6E`, `NAND01GW3B2CZA6E`, `NAND128W3A0BN6E`.
    - **no:**
      - packages "DI", "D0" and "E0", which no table has;
      - product version D in NAND512-A2C and NAND128-A, whose tables list only A–C.
- **`TODO/stage1/`** (also regenerated on every build) turns the report into work lists;
  `TODO/README.md` explains the order. `TODO/stage1/check_unsure.csv` has a `confirm` column: a row
  marked `yes` is added to `device_to_datasheet.csv` on the next build, with `how_matched`
  = "confirmed by hand (TODO/stage1/check_unsure.csv)". A row marked `no` puts the part back on
  `TODO/stage1/3_find_later.csv`, noting which datasheet was ruled out. (This list and
  `3_find_later_list.txt` were called `3_find_online…` until the user renamed them to
  "find later".) A datasheet confirmed by
  hand also wins
  over an automatic match. That matters because the automatic ranking doesn't know document
  dates. For example, an older 2014 Spansion copy of the S34MS…G2 datasheet would otherwise
  replace the 2017 Cypress revision confirmed by hand. Vendor-folder source datasheets
  aren't overridden. A hand confirmation whose `reason` starts with "per " (e.g. "per XTX
  website (told by user): …") keeps that reason in `how_matched`, so links that rest on an
  outside source rather than on the datasheet text stay recognisable. Such a link is dropped
  as soon as the part's own datasheet arrives. Answers, and rows added by hand, are kept
  when the file is regenerated.
  - **Linked by hand to a family datasheet** (two ST parts; one through an outside source):
    - **STMicroelectronics `NAND01GW3B2A`**, linked to the ST datasheet `NAND01G-B, NAND02G-B` (Rev 4.0, February 2006;
      `datasheets/ST__NAND01G-B_NAND02G-B__81ad8c.pdf`, with a second copy
      `datasheets/ST NAND01G-B NAND02G-B.PDF`).
      - **Source:** alldatasheet.com, which lists NAND01G-B as the datasheet for
        NAND01GW3B. The user found this and linked the part.
      - **Check:** the datasheet itself doesn't name `NAND01GW3B2A`. The number was
        checked against its ordering scheme (Table 29) and fits: NAND, 01G = 1 Gb,
        W = 2.7–3.6 V, 3 = x8, B = 2112-byte page, 2 = Chip Enable Don't Care,
        A = first version.
      - **Record:** its `how_matched` starts "confirmed by hand … per alldatasheet.com
        (told by user)".
    - **STMicroelectronics `NAND02GW3B2A`**, linked to the same ST datasheet `NAND01G-B, NAND02G-B` (Rev 4.0, February 2006). The user asked for it to be removed for having
      no datasheet. On checking, it turned out to be covered, so at the user's decision it
      was linked instead.
      - **Why the link is sound:** the datasheet covers both densities (its title is
        `NAND01G-B, NAND02G-B`), and it names this device itself:
        - Its product description table lists `NAND02GW3B` (2 Gbit, x8, 2.7–3.6 V,
          2048+64-byte page, 25 µs, 50 ns, 300 µs).
        - Its electronic-signature table gives NAND02GW3B the device code DAh. That
          matches the support list's ID for this part (`20 DA`).
        - Only the last two characters "2A" aren't printed with the device name. They
          decode with the datasheet's ordering scheme (Table 29): 2 = Chip Enable Don't
          Care, A = first version.
      - This is the same reasoning as for `NAND01GW3B2A` above. Here it rests on the
        datasheet alone, not on an outside source.
      - **Record:** confirmed by hand in `TODO/stage1/check_unsure.csv`.
