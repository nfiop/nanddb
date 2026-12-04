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
  `interface`, `ce_count`, `luns_per_ce`) or a value used only for checking:
  - `density`, compared with `total_size_b`;
  - `vcc_nominal_v`, which must lie in the part's Vcc range. Where a chart gives only a
    nominal voltage ("3.3V"), or different charts of the vendor give different ranges
    for the same code, the nominal voltage is used, never turned into a range.
  - `dies`, compared with `luns_per_ce` × `ce_count`.

Only what the chart itself states is entered. A chart that says "Serial NAND Flash"
without "SLC" gives no cell type, and a code's meaning is copied as the chart gives it,
not inferred from the vendor's other families.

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

Vendors whose datasheets have no numbering chart, and for which no other vendor document
is at hand (Hynix, Toshiba and Kioxia parallel parts, ESMT), aren't covered.
