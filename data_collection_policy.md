# Data collection policy

How the parts in `database.csv` were collected and how each source was turned into rows.
`build_database.py` does the conversion; rerunning it rebuilds `database.csv` from the
vendor folders (the previous file is copied to `backups/` first).

## Principles

0. **Files.** `database.csv` holds the parts. Which datasheet a part came from
   (`datasheet_file`, `datasheet_rev`) is kept apart, in `device_to_datasheet.csv`,
   keyed by vendor and device name. Both are written by `build_database.py`.
1. **Vendor sources first.** Part lists come from each vendor's own website: product
   pages, selector tools, or exported catalogs. A third-party source is used only when the
   vendor no longer exists or has no listing, and it is named below. For ST, Numonyx
   and Cypress, the source is a datasheet found through a web search; for Toshiba and
   Kioxia, datasheets and listings found through Google and alldatasheet.com; for
   Samsung and Fidelix, files found through a Google search (see below). One of the Samsung files is
   a third party's NAND support list that also covers other makers; it is the only
   source for Hynix, and adds parts to Micron, ST and Toshiba (see **NAND Flash Support
   List**).
2. **One row per part number**, exactly as the vendor lists it. Some vendors list
   orderable part numbers (with package, temperature and packing codes; Micron, Winbond,
   Spansion). Others list only the base part number for several packages (GigaDevice,
   ISSI). Rows are not expanded or merged across these two styles.
3. **Only stated values are filled in.** If a source doesn't give a value, the column
   stays empty, to be filled later from the datasheet. Nothing is assumed from part
   numbering rules or typical values.
4. **Calculated values are only exact ones:**
   - `total_size_b`: the stated density converted to bytes (1 Gb = 2^30 bits =
     134,217,728 bytes).
   - `total_size_with_oob_b`: density plus spare area, calculated only when the page
     and spare sizes are both given (`total / page × (page + spare)`).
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
8. **Parts left out when no datasheet can be found.** A few listed parts were removed
   because no datasheet could be found for them. They're kept in one list, `DROPPED`
   in `build_database.py`, each with its reason. Every rebuild prints them, and deleting
   an entry brings the part back. Currently: `PN27G02ABGG` (XTX) and all twelve W25N02MW, W25N04MW
   and W25N08MW parts (Winbond). See each vendor's section below.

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
| Dosilicon | `Dosilicon/*.html` | dosilicon.com (Dongxin Semiconductor) "PPI NAND Flash" and "SPI NAND Flash" product lists, saved as HTML | 109 |
| Eon | `Eon/devices.txt` | **alldatasheet.com** (Eon is gone and has no listing of its own) | 3 |
| ESMT | `ESMT/*.html` | esmt.com.tw "Parallel NAND" and "Serial NAND" product lists, saved as HTML, one file per page of the list (5 + 4 pages) | 36 |
| Etron Technology | `Etron/*.html` | etron.com "SPI NAND Flash" page, saved as HTML | 26 |
| GigaDevice | `GigaDevice/*.xlsx` | gigadevice.com product selector, exported as Excel (parallel NAND; SPI NAND WLCSP) | 26 |
| ISSI | `ISSI/copied-from-website.txt` | issi.com NAND tables (SPI, automotive SPI, parallel, automotive parallel), copied as text | 52 |
| Longsys | `Lexar/*.html` | **longsys.com** storage products page, saved as HTML. Longsys owns the FORESEE and Lexar brands; the listed parts are FORESEE SPI NAND. | 14 |
| Macronix | `MXIC/*.html` | mxic.com.tw "SLC NAND Flash" and "Serial NAND Flash" product pages, saved as HTML (15 pages) | 43 |
| Micron | `Micron/*-nand_full-catalog.csv` | micron.com part catalog, exported as CSV (SLC, MLC, TLC, QLC) | 154 (+5 from the NAND Flash Support List) |
| Numonyx | `Numonyx/NAND01G-B2B, NAND02G-B2C.pdf`, `Numonyx/parts_from_datasheet.txt`, `Numonyx/NAND02GW3B2DN6E.PDF` | **Both PDFs were found through a Google search.** The NAND01G-B2B/NAND02G-B2C datasheet is hosted by DigiKey; the part list in the text file was copied from its device summary. `NAND02GW3B2DN6E.PDF` is a Numonyx NAND product line card (2009) that came up in a Google search. | 49 |
| SkyHigh | `SkyHigh/*.html` | skyhighmemory.com series pages, saved as HTML: ONFI SLC NAND ML-1, ML-2, ML-3, MS-1, MS-2, SL, and the SPI NAND overview | 25 |
| STMicroelectronics | `ST/NAND128 256 512 01G.pdf`, `ST/from_NAND_datasheet.txt` | **A datasheet found through a Google search, which led to a DigiKey-provided copy of the datasheet.** The part list in the text file was copied from the datasheet's product list. | 16 (+8 from the NAND Flash Support List) |
| Spansion | `Spansion/Spansion-from-Mouser` | **Mouser catalog page** (PDF). Spansion is defunct, so there is no vendor website to look into. Only the "SPANSION SLC NAND FLASH" table is used; the NOR tables are skipped. | 19 |
| Winbond | `Winbond/*Online Purchasing Guide.csv` | winbond.com online purchasing guides, exported as CSV (QSPI, octal, parallel ONFI) | 422 |
| XTX | `XTX/SPI NAND.xlsx`, `XTX/parallel NAND.xlsx` | XTX product lists (SPI NAND, parallel NAND), as Excel files | 48 |
| Toshiba, Kioxia | `Toshiba Kioxia/*.PDF` | **Found by searching Google for the TC58NV series, and on alldatasheet.com.** Every file is an alldatasheet.com copy. Some files are not datasheets but product listings (a catalog, a brochure, a product list). | 119 + 4 (+7 Toshiba from the NAND Flash Support List) |
| Samsung | `Samsung/*.pdf`, `Samsung/sources.txt` | **A Google search for "Samsung NAND pdf"**, which led to two Samsung datasheets and a third-party NAND support list, hosted on the sites listed in `sources.txt` | 37 (7 from datasheets, 30 from the support list) |
| Hynix | `Samsung/ourdev_600104JXGI2K.pdf` | **Only from the third-party NAND Flash Support List** (see below); no Hynix document | 25 |
| Fidelix | `Fidelix/FMND2GxxU3J_5F00_Rev00.pdf`, `Fidelix/models.txt`, `Fidelix/sources.txt` | **A Google search for "Kingston SLC NAND pdf"**, which led to a Fidelix datasheet hosted on e2e.ti.com (URL in `sources.txt`) | 6 |
| | | **Total** | **1297** |

### What each source gives

- **Alliance Memory:**
  - SPI list: density, bus width, max SPI clock, package, and full geometry (page,
    spare, pages per block, block count). The script checks that the geometry adds up
    to the density. The end-of-life list gives only density and part number.
  - Parallel (AS9F) page: the product table gives density, bus width, package and speed
    (→ `t_rc_ns`). Its "Remarks" column gives page and spare size (`2K page, 128B
    Spare`). The page's second table, a part-numbering guide, isn't used.
- **Cypress:**
  - Sources: two Cypress datasheets, found by a generic Google search for Cypress NAND
    flash devices. Both copies are hosted by DigiKey. No listing from a Cypress website
    was used.
    - "S34ML01G1, S34ML02G1, S34ML04G1: 1 Gb/2 Gb/4 Gb, 3 V, SLC NAND Flash for
      Embedded", document 002-00676 Rev \*V, revised March 20, 2018.
    - "S34ML08G1: 8 Gb, 1-bit ECC, x8 I/O, 3 V, VCC NAND Flash Memory for Embedded",
      document 002-00483 Rev \*H, revised January 12, 2016. S34ML08G1 is a dual-die stack
      of two S34ML04G1 dies.
  - **One row per device, by base part number** (`S34ML04G1`), as the datasheets name
    them. The datasheets don't list orderable part numbers one by one, only an ordering
    code scheme with "valid combinations", and those aren't expanded into rows.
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
    row ("Screening"), not a part, and is skipped.
  - **eMMC is excluded:** the parallel page also lists 5 eMMC parts (DS55B…, 64GB/128GB).
    These are managed NAND, not raw NAND.
  - The saved part numbers have the site's copy-button text stuck to them ("Click on
    the Copy Parameter" or "点击复制参数"). It is removed. Spaces around the dash are
    removed too (`DS35M1GA - IB` → `DS35M1GA-IB`).
  - One part is written on the site with the letter O instead of a zero:
    `DSND8GO8S3N-JD`. It is recorded as `DSND8G08S3N-JD`, matching its `-ID` sibling.
  - Speed: an `ns` value (parallel) goes into `t_rc_ns`, an `MHz` value (SPI) into
    `spi_max_clock_mhz`.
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
- **Etron Technology:** density, part number, speed (→ `spi_max_clock_mhz`), Vdd
  (nominal) and package. Grade and the MOQ/SPQ packing quantities aren't used.
- **Eon:** part numbers only.
- **GigaDevice:**
  - density, bus width, package list, and SPI clock;
  - page size: parallel parts also give the spare size (`2K+128B`); SPI parts give the
    page size only (`2KB`);
  - "Sequential access time" goes into `t_rc_ns`.
- **ISSI:**
  - density, bus width, package list, and SPI clock;
  - "Sequential read speed (ns)" goes into `t_rc_ns`;
  - an entry like `IS34ML04G088/168` names two parts, the x8 `IS34ML04G088` and the
    x16 `IS34ML04G168`, so it becomes two rows.
- **Longsys:**
  - The page's product parameter table gives series, cell type, capacity, package and
    size, interface, Vcc range and P/N. A second table on the page (compatible
    platforms) isn't used.
  - Some part numbers have ` (R)` after them, such as `F35SQA512M-WWT (R)`. The page
    doesn't say what it means, so it is dropped and the part is recorded as
    `F35SQA512M-WWT`.
- **Macronix:**
  - The 15 saved pages are named by family, voltage and density (e.g. `SLC NAND Flash …
    3V1Gb`), but each page holds the whole family: one table per density tab, for both
    3V and 1.8V. So the pages overlap. All of them are read, each part is kept once, and
    the script checks that a part listed on several pages has the same values on each.
  - Some pages were saved with "Not Recommended Products" expanded, which adds those
    parts to the tables. Those parts are included, so the result is the union of all
    pages: 24 parallel SLC parts (MX30LF, MX30UF, MX60LF, MX60UF) and 19 serial (SPI)
    parts (MX35LF, MX35UF).
  - The tables have no density column. The density comes from the tab the table sits under
    ("3V SLC NAND Flash | 8Gb | 4Gb | 2Gb | 1Gb", tables in the same order). The script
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
  - Micron's "I/O voltage" is a nominal value, so it isn't recorded.
  - One TLC part (`MT29F512G08EBHAFJ4-3ITF:A`) is listed as `64GB`. That is read as
    gigabytes (= 512 Gb), which matches the part number.
- **Numonyx:**
  - Source: the datasheet "NAND01G-B2B, NAND02G-B2C: 1-Gbit, 2-Gbit, 2112-byte/1056-word
    page, 1.8 V/3 V, NAND flash memory", Rev 5 of 14-Apr-2008. It was found through a
    Google search, which led to a copy of the datasheet hosted by DigiKey. No listing
    from a Numonyx website was used (Numonyx no longer exists).
  - As with ST, this is a full datasheet, and `datasheet_file` and `datasheet_rev` are
    set for these parts.
  - **Parts:** the 8 part numbers in `parts_from_datasheet.txt`, copied from the
    datasheet's Table 1 (device summary). The family references `NAND01G-B2B` and
    `NAND02G-B2C` aren't parts.
  - **x16 parts:** the datasheet says the x16 organization is "only available for MCP
    products". The four x16 parts are included, because the datasheet lists them, but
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
    decodes, using Table 15, to "2-level cell".
  - **Packages** (x8, from Table 29): TSOP48 12x20mm for both; VFBGA63 9x11x1mm for
    1 Gbit and VFBGA63 9.5x12x1mm for 2 Gbit, as the table's footnotes say.
  - **Product line card** (`NAND02GW3B2DN6E.PDF`, 41 parts):
    - A two-page Numonyx flyer ("product line card, Numonyx® NAND flash memory",
      © 2009, document 108104-004) that came up in a Google search. It isn't a
      datasheet, so `datasheet_file` and `datasheet_rev` stay empty for its parts.
    - It is one table of orderable part numbers, from 128 Mb to 32 Gb: density, NAND
      family, voltage (nominal, not recorded), bus width, package type and dimension.
      Known Good Die and Bare Die parts are included; their package is recorded as
      "Known Good Die" or "Bare Die".
    - **OneNAND is excluded:** 6 parts (e.g. `NAND02GR4E0AZA6E`) are OneNAND™, NAND with
      a built-in controller and buffer behind a NOR-like interface. Like eMMC, it isn't
      raw NAND.
    - Some rows are repeated (e.g. `NAND01GR3B2CDI6`, and two OneNAND parts). Repeats
      are kept once; the script checks they're identical.
    - Cell type is SLC for all, from the family column ("SLC SP", "SLC LP", "SLC VLP").
      Page size is filled only where the card states it: 4096 for "SLC VLP (4KB)".
      "SP" and "LP" (small and large page) give no size.
    - `NAND512R4A2DDI6` is listed as 3.0 V, x8. In Numonyx part numbers R means 1.8 V
      and 4 means x16 (see the ordering scheme of the datasheet above), so the row
      contradicts itself, and its `bus_width` is left empty.
    - These parts don't overlap with the 8 datasheet parts: the line card lists other
      product versions (`NAND01GW3B2C…`, `NAND02GW3B2D…`).
- **SkyHigh:**
  - Each series page has a product datasheet table: part number, status, density,
    access time (→ `t_rc_ns`), packaging. The ML-3 and SPI pages also give page size.
    Rows that are an expanded list of datasheet files ("File Title …") are skipped,
    as are the other tables (application notes, software, design models).
  - The part numbers are SkyHigh's base part numbers (`S34ML08G2`), without package or
    temperature codes.
  - `S34ML04G3` and `S34ML08G3` are each listed twice, once with a 2KB and once with a
    4KB page. They're kept once each, with `page_size_b` empty.
  - The SkyHigh S34 base numbers don't collide with the orderable Spansion S34 numbers
    from the Mouser catalog (`S34ML01G100TFI000`). Both are kept, each under its own
    vendor.
- **STMicroelectronics:**
  - Source: the datasheet "NAND128-A, NAND256-A, NAND512-A, NAND01G-A: 128 Mbit,
    256 Mbit, 512 Mbit, 1 Gbit (x8/x16) 528 Byte/264 Word Page, 1.8V/3V, NAND Flash
    Memories", revision 7.0 of 02-Jul-2004, marked "Preliminary Data". It was found
    through a Google search, which led to a copy of the datasheet provided by DigiKey.
    No listing from ST's own website was used.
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
  - The file is a one-page Mouser catalog PDF, "SPANSION Flash Memory" (Mouser
    Electronics, September 2014). It's read with `pdftotext -layout`.
  - **NOR flash is excluded.** The page has four tables: "SPANSION SLC NAND FLASH",
    "MIRRORBIT® ECLIPSE FLASH NON-VOLATILE MEMORY", "FLOATING GATE NOR FLASH MEMORY
    PRODUCTS" and "PAGE-MODE INTERFACE FLASH MEMORY". Only the first table is read: from
    its heading up to the MirrorBit heading. The NOR tables (S25FL, S25FS, S29GL...) are
    never parsed. Within the NAND table, only rows whose Spansion part number starts with
    `S34` are taken. All 19 rows are taken, and no `S34` part appears in the NOR tables.
  - Each row gives the Mouser stock number, Spansion part number, package, memory size
    (Gbit), access time, organization, supply voltage, max operating current, timing type
    and prices. Used: part number → `device_name`; package → `package`; memory size →
    `datasheet_capacity` and `total_size_b`; supply voltage range → `vcc_min_v` and
    `vcc_max_v`. Every part is SLC (from the table heading) and parallel. Not used: the
    Mouser stock number, current, timing type ("Asynchronous" for all) and prices.
  - Mouser lists both x8 and x16 organizations for most parts, so `bus_width` is left
    empty. Mouser's "access time" is left out for the same reason (unclear meaning).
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
    - the W25N02LW datasheet mentions "W25N02MWxxxG/T/R" in a register table, but
      that is a copy-paste slip in it, not a W25N02MW datasheet.
- **XTX:**
  - Two sheets: parallel NAND (11 parts, 10 kept) and SPI NAND (38 parts). The parallel sheet's
    headers are in English, the SPI sheet's in Chinese (产品型号 part number, 容量
    capacity, 电压 voltage, 温度范围 temperature range); both have the same columns.
  - Used: part number, capacity, Vcc range (`2.7 to 3.6V`, `1.7~1.9V`) and package.
    Temperature and status are left out. The "Data Sheet" column isn't recorded.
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
    PDFs say "Provided By ALLDATASHEET.COM").
  - **Not all files are datasheets.** Some are product listings that came up under a
    part number's name:
    - `TC58NVG2S0FTA00*.PDF` is a Toshiba web page, "Product list of NAND Flash Memory
      SLC Middle Capacity", saved as PDF in August 2012 (34 parts).
    - `THGAF4G8N2LBAIR*.PDF` is the Toshiba "Semiconductor Catalog Mar. 2016, Flash
      Memory" (67 raw NAND parts read). The file is named after THGAF4G8N2LBAIR, a part
      number that doesn't appear in the catalog text. The catalog's "NAND Flash Memories
      with an Integrated Controller" (e-MMC, UFS) section isn't read: that's managed
      NAND, not raw NAND.
    - `TC58NVG0S3HTA00.PDF` (and copies -1, -3, -4) is a 2-page Toshiba brochure, "SLC
      NAND & BENAND" (August 2016), with SLC NAND and BENAND product lists (66 parts).
      Only `TC58NVG0S3HTA00-2.PDF` is that part's datasheet.
  - **Duplicate files:** several files are byte-identical copies (`…-1.PDF` to `…-4.PDF`).
    Each distinct document is read once.
  - **Datasheets** (14 documents, 15 parts): TC58NVG0S3AFT05, TC58NVG0S3ETA00,
    TC58NVG0S3HBAI4, TC58NVG0S3HBAI6, TC58NVG0S3HTA00, TC58NVG0S3HTAI0,
    TC58NVG1S3BFT00 (also covers the x16 TC58NVG1S8BFT00), TC58NVG1S3ETA00,
    TC58NVG2S3ETA00, TC58NYG1S3EBAI5, TH58BVG3S0HBAI4, TH58BVG3S0HBAI6, TH58BVG3S0HTAI0,
    TH58BYG3S0HBAI4.
    - Read: bus width and density (title), page + spare, pages per block and block
      count ("organized as …"; checked against the density and against the valid-blocks
      maximum), Vcc range (DC operating conditions), `t_rc_ns` and `t_wc_ns` (min),
      `t_r_us` (max), `t_prog_us` and `t_bers_ms` (typical), and package.
    - For BENAND parts (TH58B…), `t_prog_us` and `t_r_us` are the single-page values
      (340 µs typical; 220 µs max).
    - `id_bytes`: the leading bytes of the ID code table that have one stated value.
      Older datasheets give later bytes as "See table" or "15h or 95h" (they vary with
      options), so only maker and device code are recorded for those (e.g. `98 D1`).
      For the x16 TC58NVG1S8BFT00, no ID is recorded (the table doesn't separate x8/x16).
    - `cell_type` SLC from ID byte 3 (bits I/O4–I/O3 = 00, "2 level cell") where that
      byte is stated; otherwise from a listing that calls the part SLC.
    - `datasheet_rev` is the date printed in the datasheet's page footers, with its
      revision letter (e.g. `2019-10-01C`).
  - **Toshiba or Kioxia** (best effort): a part is **Kioxia** when it is covered by a
    Kioxia-branded datasheet ("© … KIOXIA Corporation"). These are the four
    TC58NVG0S3H… datasheets of 2019: TC58NVG0S3HBAI4, TC58NVG0S3HBAI6, TC58NVG0S3HTA00
    and TC58NVG0S3HTAI0. Every other part is **Toshiba**: all the other documents carry
    Toshiba branding. The 2018 BENAND datasheets say "Toshiba Memory Corporation", the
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
    | `uqyp38toqsd0y0lgr232q3iohad9qz56.pdf` | https://lightcom.su/upload/iblock/599/uqyp38toqsd0y0lgr232q3iohad9qz56.pdf | Samsung datasheet "128M x 8 Bit / 256M x 8 Bit NAND Flash Memory" for K9F1G08R0A, K9F1G08U0A and K9K2G08U1A, last revision 1.0 (Jan. 27, 2006). The PDF is a ChipFind.net copy. |
    | `k9f1g08u0d.pdf` | https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/imx-processors/39739/1/k9f1g08u0d.pdf | Samsung datasheet "K9F1G08U0D, 1Gb NAND Flash, Single-Level-Cell (1bit/cell)", Rev. 1.1, Nov. 2010. The PDF is a DataSheet4U copy. |
    | `ourdev_600104JXGI2K.pdf` | https://d1.amobbs.com/bbs_upload782111/files_35/ourdev_600104JXGI2K.pdf | **Not a Samsung document:** a third party's "NAND Flash Support List", Revision V2.07, updated 2007-10-26. It lists NAND parts of several makers; see **NAND Flash Support List** below for how it is used. |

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
      the 3rd ID byte is "Don't care", so only maker and device code are recorded
      (`EC A1` for K9F1G08R0A, `EC F1` for K9F1G08U0A). For K9K2G08U1A the datasheet says
      the ID is "Same as each K9F1G08U0A in it", so `EC F1` is recorded.
    - `cell_type` SLC for K9F1G08U0D (datasheet title, "Single-Level-Cell"). The 2006
      datasheet doesn't state the cell type, so it's empty for its parts.
  - The other 30 Samsung parts come from the support list (see **NAND Flash Support
    List** below). Those are base part numbers without a package suffix, so a chip can
    appear twice: `K9F1G08U0A` (support list) and `K9F1G08U0A-P` (datasheet). Where
    they describe the same chip they agree (page size, Vcc range, device code).
- **NAND Flash Support List** (`Samsung/ourdev_600104JXGI2K.pdf`):
  - **What it is:** a third party's compatibility list, "NAND Flash Support List",
    Revision V2.07, updated 2007-10-26. It is 3 pages long, and its notes are in
    Chinese. It names no company, so whose list it is (presumably a controller or
    device maker listing the NAND chips its product supports) is not known. **It is not
    a document by any of the NAND makers**: its values are that third party's, not the
    manufacturers'.
  - **Where it came from:** the Google search for "Samsung NAND pdf" (see Samsung). It
    is hosted on amobbs.com, a forum's file upload area:
    https://d1.amobbs.com/bbs_upload782111/files_35/ourdev_600104JXGI2K.pdf
  - **What it lists:** 90 rows in four tables: SLC small block, SLC large block, MLC
    large block, and "Others". Each row gives manufacturer, part number, density,
    organization, SLC/MLC, block type, block size, page size, maker code, device code,
    operating voltage, application status and comments.
  - **What is used:** the rows of named NAND makers, under their vendor names in this
    database:

    | Manufacturer in the list | Vendor in the database | Rows | Added |
    |---|---|---|---|
    | SAMSUNG | Samsung | 30 | 30 |
    | HYNIX | Hynix | 25 | 25 (no other source for Hynix) |
    | ST | STMicroelectronics | 9 | 8 |
    | TOSHIBA | Toshiba | 8 | 7 |
    | Micron | Micron | 5 | 5 |

  - **Toshiba, not Kioxia:** the list's Toshiba parts are recorded under Toshiba, as
    the list names them (2007, before Kioxia existed).
  - **Not used:**
    - The "Others" table: 10 rows with no manufacturer named, and 3 StarRam rows. Most
      of these rows have a comment saying their ID is the same as a Micron or Hynix part
      (e.g. "ID同MT29F4G08AAA", "ID same as MT29F4G08AAA").
    - The "Organization" (e.g. `128MBx2` for two-chip parts), "Application Status"
      (`D/A`) and "Comments" columns. The colour coding the notes describe (grey = EOL,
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
- **Fidelix** (`Fidelix/`):
  - **How it was found:** a Google search for "Kingston SLC NAND pdf". It led to a
    Fidelix datasheet hosted on TI's E2E support forum (as recorded in
    `Fidelix/sources.txt`):
    https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/791/FMND2GxxU3J_5F00_Rev00.pdf
    The datasheet doesn't mention Kingston; it is a Fidelix document.
  - **Source:** the datasheet "SLC NAND FLASH (FMND2GxxU3J), 2Gbit (256M x 8bit /
    128M x 16bit) NAND Flash Memory", Rev. 0.0, Dec. 2017, marked "Confidential"
    (a PowerPoint-made PDF).
  - **Parts:** the 6 part numbers in `models.txt`: FMND2G08U3J-IA/-ID/-IF (x8) and
    FMND2G16U3J-IA/-ID/-IF (x16).
    - `models.txt` was copied from the datasheet's Table 1 (product list) with one field
      per line (part number, organization, operating range, package), separated by
      blank or space-only lines. It is read four fields at a time.
    - Every part is checked against Table 1, and they all match.
  - **Read from the datasheet:**
    - bus width, Vcc 2.7–3.6 V and package (Table 1);
    - cell type SLC ("Single-level Cell (SLC) Technology") and ONFI 1.0 (feature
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
  - The block size line also says "(128K+8K) bytes or (128K+4K) bytes". The page-size
    table gives 128 spare bytes per page for both bus widths, so 128 is recorded.
  - The datasheet's maker code is ADh, which is the code also used by Hynix parts.
    It is recorded as the datasheet gives it.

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
    as an X-ON Electronics "similar products" ad listing unrelated parts, aren't read.
  - **Which files count as datasheets:** a file counts only if its text is readable and it
    has at least two of: AC characteristics, DC characteristics, absolute maximum ratings,
    Read ID. Selection guides, brochures, product lists, web-page printouts and application
    notes don't count.
  - **What goes into `device_to_datasheet.csv`:** a part gets a datasheet only on firm
    evidence:
    - **exact:** the datasheet names the part number itself, outside its revision history.
      A part number followed by a code in parentheses counts as one part number, because
      ESMT writes the part `F50D1G41LB(2M)` as "F50D1G41LB (2M)", and
      "F59D1G81LB / F59D1G161LB (2M)" gives the code to both parts. Combined part numbers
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
      explains it in "Winbond's Renewable Energy Products": "To indicate the part
      manufactured by renewable energy, the 13th code in the part No. is marked as 'G'".
      The electricity used to make the part came from renewable energy; the device
      itself is the same. It is not the "G" option letter within the 12-character number
      (e.g. the G in `W25N02LWCBIG`). This was first suggested by ChatGPT and then
      checked against Winbond's guide.
      - **Rule:** a Winbond part of 13 characters ending in "G" takes the datasheet and
        revision of its 12-character base part, if the base part has one and the part has
        no datasheet of its own. `how_matched` then says "datasheet of <base>: …".
      - If the base part has no datasheet, the "G" part stays on the find-online list
        with it.
  - **Same vendor family only:** the file's vendor prefix must belong to the part's vendor
    family: Toshiba/Kioxia; Spansion/Cypress/Infineon/SkyHigh; ST/Numonyx/Micron;
    Longsys/Lexar; Dosilicon/Fidelix (Dosilicon took over Fidelix's NAND line); otherwise
    the vendor itself.
  - **Weaker evidence stays out of the CSV.** It is listed in `datasheet_report.md` as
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
      than revisions. For example, Macronix's "MX30LF1G18AC J Grade" datasheet is dated
      after the standard MX30LF1G18AC v1.2 datasheet.
    - Only then, among the copies of the chosen document, is the file whose name is
      closest to the part number recorded. File-name similarity never decides between
      different documents.
    - The other documents are listed in the report.
  - Datasheets from the vendor folders (ST, Numonyx, Cypress, Toshiba/Kioxia, Samsung,
    Fidelix) are kept as they were, with `how_matched` = "source datasheet (vendor folder)".
- **`datasheet_rev`** is empty for files from `datasheets/`. Their revision isn't read from
  the document, and the file names aren't a reliable source for it.
- **`datasheet_report.md`** is regenerated on every build. It lists:
  - the unsure candidates, grouped by datasheet;
  - parts named in more than one datasheet;
  - **missing parts to find on the Internet**, per vendor;
  - unreadable PDFs, with the parts their file names suggest;
  - files that aren't datasheets, identical copies, and datasheets that match no part.
- **`TODO/`** (also regenerated on every build) turns the report into work lists; its
  `README.md` explains the order. `TODO/check_unsure.csv` has a `confirm` column: a row
  marked `yes` is added to `device_to_datasheet.csv` on the next build, with `how_matched`
  = "confirmed by hand (TODO/check_unsure.csv)". A row marked `no` puts the part back on
  `TODO/3_find_online.csv`, noting which datasheet was ruled out. A datasheet confirmed by
  hand also wins
  over an automatic match. That matters because the automatic ranking doesn't know document
  dates. For example, an older 2014 Spansion copy of the S34MS…G2 datasheet would otherwise
  replace the 2017 Cypress revision confirmed by hand. Vendor-folder source datasheets
  aren't overridden. A hand confirmation whose `reason` starts with "per " (e.g. "per XTX
  website (told by user): …") keeps that reason in `how_matched`, so links that rest on an
  outside source rather than on the datasheet text stay recognisable. Such a link is dropped
  as soon as the part's own datasheet arrives. Answers, and rows added by hand, are kept
  when the file is regenerated.
