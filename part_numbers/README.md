# Part-numbering charts

Most NAND datasheets explain how the vendor builds a part number: a few characters for
the density, one for the supply voltage, two for the bus width, and so on. These two
tables write those charts down, so that a part number can be decoded
(`utils/decode_part.py`).

| File | One row per | Columns |
|---|---|---|
| `schemes.csv` | numbering scheme (a vendor's family of part numbers) | `vendor`, `scheme`, `pattern`, `datasheet_file`, `page` |
| `codes.csv` | code of a field, and a column it sets | `vendor`, `scheme`, `field`, `code`, `column`, `value` |

- **`pattern`** is a Python regular expression matched at the start of the part number.
  Each field of the chart is a named group (`(?P<voltage>[LU])`). Characters the
  database doesn't use (package, temperature, packing) are left out.
- **`datasheet_file` and `page`** locate the chart. Most vendors print the same chart in
  every datasheet of a family; one of them is named.
- **`vendor`** may name several vendors separated by `|`, where parts of one family are
  listed under more than one name (`SkyHigh|Spansion|Cypress`).
- **`column`** is a database column (`bus_width`, `cell_type`, `vcc_min_v`, `vcc_max_v`,
  `vccq_min_v`, `vccq_max_v` (only where the chart gives a separate I/O supply),
  `interface`, `ce_count`, `luns_per_ce`, `page_size_b`, `pages_per_block`, `package`)
  or a value used only for checking:
  - `density`, compared with `total_size_b`;
  - `vcc_nominal_v`, which must lie in the part's Vcc range. Where a chart gives only a
    nominal voltage ("3.3V"), or different charts of the vendor give different ranges
    for the same code, the nominal voltage is used, never turned into a range.
  - `dies`, compared with `luns_per_ce` × `ce_count`.

Only what the chart itself states is entered. A chart that says "Serial NAND Flash"
without "SLC" gives no cell type, and a code's meaning is copied as the chart gives it,
not inferred from the vendor's other families.

## Package codes

Where a chart gives the package codes, the pattern reads the code (a group named
`package`) and `codes.csv` gives the package as the chart describes it ("8-pad WSON
8x6mm", "48-pin TSOP I", "BGA"). The families with package codes: Winbond `W25N`
and `W29N`, Samsung `K9`, Toshiba/Kioxia, Micron (all three schemes), Macronix `MX35`,
XTX, SkyHigh/Spansion `S34`, Longsys `F35`, Etron, Alliance `AS5F`, and ST/Numonyx.

- **Only the chart's codes:** a code the scheme's chart doesn't list isn't decoded,
  even where another datasheet of the family defines it.
- **Left out:** a code the chart gives two meanings: Samsung's `D` ("Daisychain
  Sample" and "63-TBGA"), and ST's `ZA` and `ZB`, which are VFBGA55/TFBGA55 or
  VFBGA63/TFBGA63 depending on the density.
- **Checking:** `decode_part.py --check` compares the decoded package with the part's
  package, both named as `ic_packages.csv` names them (`build.py`): family, pin count and
  body size must agree where both state them. All land-grid arrays count as one family
  (Samsung's decoder says ULGA where its datasheets say TLGA), and sizes are compared
  only in mm (a "16-pin SO 10.3mm x 10.3mm" is the "16-pin SOP 300 mils").
- **Filling:** the build fills only an empty package cell from the code. Most parts
  without a package are base part numbers, which carry no package code.

## How the database uses them

- `python3 utils/decode_part.py --check` compares every part's columns with its decoded
  values, and runs on every push. Where both are known they must agree.
- The build fills **empty** cells only from the decoded values. A value the datasheet
  states elsewhere always comes first. Such values are listed in
  `filled_from_datasheets.csv` with the rule `part number: <scheme> numbering chart` and
  the chart's datasheet and page.
- A nominal voltage picks, among the supply ranges a datasheet for several devices
  states, the one range that contains it.

Samsung's datasheets have no chart; its `K9` scheme comes from Samsung's own *NAND Flash
Code Information* (a three-page part-number decoder, last updated August 2009), which
the user provided (`datasheets/K9F2G08U0B-PIB0-name-decoder.pdf`). Its mode digit `0`
("Normal", beside "Dual nCE", "Quad nCE"...) is read as one CE#. That reading was
checked against every Samsung datasheet in the collection: none of the mode-0 parts has
a second chip enable, and every mode-1 and mode-5 part has. Likewise, the small
classifications `F` ("SLC Normal"), `G` ("MLC Normal") and `T` ("SLC SINGLE") are read
as one die, beside the die-stack codes (`K` "SLC Die Stack", `L` DDP, `H` QDP, ...): all
11 Samsung `F`/`G` parts whose LUN count was known have one LUN.

Hynix, Toshiba and Kioxia parallel datasheets have no chart either. The user provided their
vendors' own decoders:

- **Hynix:** *NAND Flash Part Numbering* for `HY27` part numbers (October 2005), and the
  December 2007 *Part Number System Change Notice*, which repeats that chart with two
  more classification codes (`K`, `W`) and adds the newer `H27` scheme. The table follows
  the 2007 copy (`datasheets/hynix-nand-flash-part-number-decoding-2007.pdf`, page 3).
  - Supply `L` (2.7 V) and `S` (1.8 V) are nominal voltages, used for checking only.
  - Mode `D` ("Dual Interface") gives no CE count; mode letters the chart doesn't list
    give none.
- **Toshiba and Kioxia:** *Part Number Decoder for Toshiba NAND Flash*, revision 1.3 (2010),
  for 56 nm to 24 nm raw NAND (`datasheets/Nand_Toshiba_NEW.pdf`, pages 4-6).
  - The organization digit gives the width, page size and block size. The mode gives
    the CE count.
  - After the package code, the mode comes before the package-size digit
    (`TC58NVG0S3HBAI4`: `BA`, mode `I`, size `4`). The size digits don't match these
    parts' packages, so they aren't used.
  - BENAND parts (`TC58BVG…`) and serial parts (`TC58CVG…`) use interface letters the
    2010 decoder doesn't define, and aren't decoded.
- **ISSI:** ISSI's *Flash Part Decoder* (March 2023, `datasheets/issi-flash-partdecoder.pdf`)
  has an SLC NAND section. It gives the same codes as the charts in ISSI's datasheets,
  which the table already holds.

ESMT parts aren't covered: their datasheets have no numbering chart, and no ESMT decoder
document is at hand.
